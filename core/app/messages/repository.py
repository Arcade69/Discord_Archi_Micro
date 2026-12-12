import json
from uuid import UUID

import asyncpg

MESSAGE_COLUMNS = "m.id, m.channel_id, m.author_id, u.username AS author_name, m.content, m.created_at, m.edited_at"


async def lock_idempotency_key(conn: asyncpg.Connection, user_id: UUID, key: str) -> None:
    await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", f"{user_id}:{key}")


async def find_idempotent(conn, user_id: UUID, key: str) -> asyncpg.Record | None:
    return await conn.fetchrow(
        """
        SELECT request_hash, response_json
        FROM idempotency_keys
        WHERE user_id = $1 AND key = $2
        """,
        user_id, key,
    )


async def insert_message(conn, channel_id: UUID, author_id: UUID, content: str) -> asyncpg.Record:
    return await conn.fetchrow(
        f"""
        WITH m AS (
            INSERT INTO messages (channel_id, author_id, content) VALUES ($1, $2, $3)
            RETURNING id, channel_id, author_id, content, created_at, edited_at
        )
        SELECT {MESSAGE_COLUMNS} FROM m JOIN users u ON u.id = m.author_id
        """,
        channel_id, author_id, content,
    )


async def insert_idempotency(
    conn,
    user_id: UUID,
    key: str,
    request_hash: str,
    message_id: int,
    response: dict,
) -> None:
    await conn.execute(
        """
        INSERT INTO idempotency_keys
            (user_id, key, request_hash, message_id, response_json)
        VALUES ($1, $2, $3, $4, $5::jsonb)
        """,
        user_id,
        key,
        request_hash,
        message_id,
        json.dumps(response, separators=(",", ":")),
    )


async def fetch_page(pool, channel_id: UUID, before: int | None, limit: int) -> list[asyncpg.Record]:
    return await pool.fetch(
        f"""
        SELECT {MESSAGE_COLUMNS} FROM messages m JOIN users u ON u.id = m.author_id
        WHERE m.channel_id = $1 AND m.deleted_at IS NULL AND ($2::bigint IS NULL OR m.id < $2)
        ORDER BY m.id DESC LIMIT $3
        """,
        channel_id, before, limit,
    )


async def update_message(conn, message_id: int, author_id: UUID, content: str) -> asyncpg.Record | None:
    return await conn.fetchrow(
        f"""
        WITH m AS (
            UPDATE messages SET content = $3, edited_at = now()
            WHERE id = $1 AND author_id = $2 AND deleted_at IS NULL
            RETURNING id, channel_id, author_id, content, created_at, edited_at
        )
        SELECT {MESSAGE_COLUMNS} FROM m JOIN users u ON u.id = m.author_id
        """,
        message_id, author_id, content,
    )


async def soft_delete(conn, message_id: int, author_id: UUID) -> UUID | None:
    return await conn.fetchval(
        """
        UPDATE messages SET deleted_at = now()
        WHERE id = $1 AND author_id = $2 AND deleted_at IS NULL RETURNING channel_id
        """,
        message_id, author_id,
    )
