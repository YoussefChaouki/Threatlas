"""Ingest the Threat Pattern Library into pgvector (semantic memory).

Sources:

1. **MITRE ATLAS techniques**, parsed from the release bundled with the
   ATLAS MCP server (overridable via ``ATLAS_DATA_PATH``). The server's own
   loader is reused so the two stay consistent.

2. **OWASP LLM Top 10**, from :mod:`mirador.owasp`.

For every pattern we compute a 1536-dim ``text-embedding-3-small``
embedding and upsert into the ``threat_patterns`` table. The upsert is
keyed by ``pattern_id`` (UNIQUE) so re-running the script is idempotent:
existing patterns get their embedding/metadata refreshed, new ones are
inserted.

Run:

    python scripts/ingest_patterns.py

The script prints two counters:
* *Inserted* — patterns absent before this run.
* *Refreshed* — patterns already present whose embedding was updated.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

import asyncpg
import structlog

from mirador.azure_identity import openai_client_args, postgres_connect_args
from mirador.memory.postgres import to_asyncpg_dsn
from mirador.owasp import OWASP_LLM_TOP10, OWASP_VERSION
from mirador.settings import get_settings

logger = structlog.get_logger(__name__)


# ---------------------------------------------------------------------------
# Data shape
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PatternToIngest:
    """In-memory view of a row before the embedding has been computed."""

    source_type: str
    pattern_id: str
    name: str
    pattern_text: str
    metadata: dict[str, Any]


# ---------------------------------------------------------------------------
# Source builders
# ---------------------------------------------------------------------------


def owasp_patterns() -> list[_PatternToIngest]:
    """Return the OWASP LLM Top 10 entries as ingestable patterns."""
    return [
        _PatternToIngest(
            source_type="owasp_llm",
            pattern_id=category.code,
            name=category.name,
            pattern_text=f"{category.name}. {category.summary}",
            metadata={"version": OWASP_VERSION},
        )
        for category in OWASP_LLM_TOP10.values()
    ]


def atlas_patterns(path: Path | None = None) -> list[_PatternToIngest]:
    """Return MITRE ATLAS techniques as ingestable patterns.

    Args:
        path: Optional ATLAS v6 YAML file. Defaults to ``$ATLAS_DATA_PATH``,
            then to the release bundled with the ATLAS MCP server.

    Raises:
        Exception: ``AtlasLoadError`` when the file is missing or invalid. A
            library without ATLAS must not pass for a successful ingestion.
    """
    return [
        _PatternToIngest(
            source_type="atlas",
            pattern_id=t.technique_id,
            name=t.name,
            pattern_text=f"{t.name}. {t.description}",
            metadata={
                "tactic": t.tactic,
                "url": t.url,
                "mitigations": list(t.mitigations),
            },
        )
        for t in _load_atlas_techniques(path)
    ]


def _load_atlas_techniques(path: Path | None) -> list[Any]:
    """Reuse the ATLAS MCP server's loader without polluting sys.path globally."""
    loader_dir = str(Path(__file__).resolve().parent.parent / "mcp_servers" / "atlas")
    sys.path.insert(0, loader_dir)
    try:
        from atlas_loader import (  # type: ignore[import-not-found]
            DEFAULT_DATA_PATH,
            load_atlas_techniques,
        )
    finally:
        sys.path.remove(loader_dir)
    source = path or os.environ.get("ATLAS_DATA_PATH") or DEFAULT_DATA_PATH
    return list(load_atlas_techniques(source))


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------


_EMBED_BATCH_SIZE = 100


async def compute_embeddings(
    texts: Sequence[str],
    *,
    model: str,
    client_args: dict[str, Any],
    batch_size: int = _EMBED_BATCH_SIZE,
) -> list[list[float]]:
    """Embed ``texts`` with the OpenAI embeddings endpoint in batches.

    Args:
        texts: Documents to embed.
        model: Embedding model identifier (e.g. ``text-embedding-3-small``).
        client_args: Credentials for the OpenAI client.
        batch_size: Maximum number of texts per request.

    Returns:
        One embedding vector per input text, preserving order.
    """
    from openai import AsyncOpenAI

    client = AsyncOpenAI(**client_args)
    embeddings: list[list[float]] = []
    for batch in _chunked(texts, batch_size):
        response = await client.embeddings.create(model=model, input=list(batch))
        embeddings.extend([item.embedding for item in response.data])
    return embeddings


def _chunked(items: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


# ---------------------------------------------------------------------------
# Database upsert
# ---------------------------------------------------------------------------


_UPSERT_SQL = """
INSERT INTO threat_patterns (
    id, source_type, pattern_id, name, pattern_text, metadata, embedding
) VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7::vector)
ON CONFLICT (pattern_id) DO UPDATE SET
    source_type = EXCLUDED.source_type,
    name = EXCLUDED.name,
    pattern_text = EXCLUDED.pattern_text,
    metadata = EXCLUDED.metadata,
    embedding = EXCLUDED.embedding
RETURNING (xmax = 0) AS inserted
"""


async def upsert_patterns(
    pool: Any,
    patterns: Sequence[_PatternToIngest],
    embeddings: Sequence[Sequence[float]],
) -> tuple[int, int]:
    """Upsert ``patterns`` with their embeddings, returning (inserted, refreshed).

    The ``RETURNING (xmax = 0) AS inserted`` trick distinguishes brand-new
    rows (``xmax = 0``) from rows that existed before this transaction —
    a standard PostgreSQL idiom that lets the script report progress
    without an extra SELECT.
    """
    if len(patterns) != len(embeddings):
        raise ValueError(
            f"pattern/embedding length mismatch: {len(patterns)} vs {len(embeddings)}",
        )

    inserted = 0
    refreshed = 0
    async with pool.acquire() as conn:
        async with conn.transaction():
            for pattern, embedding in zip(patterns, embeddings, strict=True):
                row = await conn.fetchrow(
                    _UPSERT_SQL,
                    str(uuid4()),
                    pattern.source_type,
                    pattern.pattern_id,
                    pattern.name,
                    pattern.pattern_text,
                    json.dumps(pattern.metadata),
                    _vector_literal(embedding),
                )
                if row is not None and row["inserted"]:
                    inserted += 1
                else:
                    refreshed += 1
    return inserted, refreshed


def _vector_literal(embedding: Sequence[float]) -> str:
    """Render an embedding as the pgvector literal ``[v1,v2,...]``."""
    return "[" + ",".join(f"{x:.8f}" for x in embedding) + "]"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


async def main() -> None:
    """Run the full ingestion pipeline."""
    settings = get_settings()
    patterns = owasp_patterns() + atlas_patterns()
    logger.info(
        "ingest_start",
        owasp=len(OWASP_LLM_TOP10),
        atlas=len(patterns) - len(OWASP_LLM_TOP10),
    )
    embeddings = await compute_embeddings(
        [p.pattern_text for p in patterns],
        model=settings.embedding_model,
        client_args=openai_client_args(),
    )

    pool = await asyncpg.create_pool(
        dsn=to_asyncpg_dsn(settings.postgres_dsn),
        min_size=1,
        max_size=4,
        **postgres_connect_args(),
    )
    try:
        inserted, refreshed = await upsert_patterns(pool, patterns, embeddings)
    finally:
        await pool.close()

    print(  # noqa: T201 — script output is the user-facing summary
        f"{inserted} patterns ingested, {refreshed} already existed",
    )
    logger.info("ingest_done", inserted=inserted, refreshed=refreshed)


if __name__ == "__main__":
    asyncio.run(main())
