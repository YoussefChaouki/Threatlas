"""Postgres connection helpers."""


def to_asyncpg_dsn(dsn: str) -> str:
    """Strip SQLAlchemy-style driver suffix that asyncpg doesn't accept.

    Settings stores ``postgresql+asyncpg://…`` to document the intended
    driver, but :func:`asyncpg.create_pool` only understands ``postgresql://``
    or ``postgres://``. Normalising here keeps the canonical form in
    ``.env`` while still booting the pool.
    """
    return dsn.replace("postgresql+asyncpg://", "postgresql://", 1)
