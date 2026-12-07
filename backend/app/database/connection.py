from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

import asyncpg
from fastapi import FastAPI, Request, WebSocket

from app.config import Settings

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


async def init_pools(app: FastAPI, settings: Settings) -> None:
    app.state.db = await asyncpg.create_pool(
        settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
    )
    # Base secondaire (images/fichiers) : optionnelle, non utilisée par le MVP.
    app.state.media_db = (
        await asyncpg.create_pool(settings.media_database_url, min_size=1, max_size=5)
        if settings.media_database_url
        else None
    )


async def close_pools(app: FastAPI) -> None:
    await app.state.db.close()
    if app.state.media_db is not None:
        await app.state.media_db.close()


def get_pool(conn: Request | WebSocket) -> asyncpg.Pool:
    return conn.app.state.db


@asynccontextmanager
async def transaction(pool: asyncpg.Pool) -> AsyncIterator[asyncpg.Connection]:
    async with pool.acquire() as conn:
        async with conn.transaction():
            yield conn


async def apply_migrations(pool: asyncpg.Pool) -> None:
    """Applique les fichiers .sql de migrations/ dans l'ordre, une seule fois chacun."""
    async with pool.acquire() as conn:
        await conn.execute("SELECT pg_advisory_lock(7265001)")
        try:
            await conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
            )
            done = {r["name"] for r in await conn.fetch("SELECT name FROM schema_migrations")}
            for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if path.name in done:
                    continue
                async with conn.transaction():
                    await conn.execute(path.read_text(encoding="utf-8"))
                    await conn.execute("INSERT INTO schema_migrations (name) VALUES ($1)", path.name)
        finally:
            await conn.execute("SELECT pg_advisory_unlock(7265001)")
