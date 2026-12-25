"""Apply the SQL migrations in order, once each.

Locally, docker compose applies them when the database volume is created. On
Azure this script runs as a job, under an identity that owns the schema, and
gives the API's own identity only the rights it needs (``DB_APP_ROLE``).

Run:

    python scripts/migrate.py
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

import asyncpg
import structlog

from mirador.azure_identity import postgres_connect_args
from mirador.memory.postgres import to_asyncpg_dsn
from mirador.settings import get_settings

logger = structlog.get_logger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "db" / "migrations"
# Serialises two jobs started at the same time.
_LOCK_KEY = 72_616_341


def read_migrations(directory: Path = MIGRATIONS_DIR) -> dict[str, str]:
    """Return the SQL of every migration, by file name, in order."""
    return {path.name: path.read_text(encoding="utf-8") for path in sorted(directory.glob("*.sql"))}


async def apply_migrations(conn: Any, migrations: dict[str, str]) -> list[str]:  # noqa: ANN401
    """Run every migration not recorded yet and return their names."""
    await conn.execute("SELECT pg_advisory_lock($1)", _LOCK_KEY)
    try:
        await conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
        )
        done = {row["name"] for row in await conn.fetch("SELECT name FROM schema_migrations")}
        applied: list[str] = []
        for name, sql in migrations.items():
            if name in done:
                continue
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute("INSERT INTO schema_migrations (name) VALUES ($1)", name)
            applied.append(name)
        return applied
    finally:
        await conn.execute("SELECT pg_advisory_unlock($1)", _LOCK_KEY)


async def role_exists(conn: Any, role: str) -> bool:  # noqa: ANN401
    """Tell whether a database role already exists."""
    return bool(await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role))


async def grant_app_role(conn: Any, role: str) -> None:  # noqa: ANN401
    """Let the API read patterns and read or write reports, nothing more."""
    quoted = '"' + role.replace('"', '""') + '"'
    await conn.execute(
        f"GRANT USAGE ON SCHEMA public TO {quoted};"
        f"GRANT SELECT ON threat_patterns TO {quoted};"
        f"GRANT SELECT, INSERT, UPDATE ON threat_report_summaries TO {quoted};"
    )


async def main() -> None:
    """Migrate the database, then prepare the API's role when asked to."""
    dsn = to_asyncpg_dsn(get_settings().postgres_dsn)
    connect_args = postgres_connect_args()
    conn = await asyncpg.connect(dsn, **connect_args)
    try:
        applied = await apply_migrations(conn, read_migrations())
        logger.info("migrations_done", applied=applied)

        role = os.environ.get("DB_APP_ROLE")
        if role:
            if not await role_exists(conn, role):
                # Azure only exposes this function in the "postgres" database.
                admin = await asyncpg.connect(dsn, database="postgres", **connect_args)
                try:
                    await admin.execute(
                        "SELECT * FROM pgaadauth_create_principal($1, false, false)", role
                    )
                finally:
                    await admin.close()
            await grant_app_role(conn, role)
            logger.info("app_role_ready", role=role)
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
