from datetime import datetime

import asyncpg


async def upsert_user(pool: asyncpg.Pool, issuer: str, subject: str, username: str) -> asyncpg.Record:
    return await pool.fetchrow(
        """
        INSERT INTO users (oidc_issuer, oidc_subject, username)
        VALUES ($1, $2, $3)
        ON CONFLICT (oidc_issuer, oidc_subject) DO UPDATE SET username = EXCLUDED.username
        RETURNING id, username
        """,
        issuer, subject, username,
    )


async def insert_session(
    pool: asyncpg.Pool, user_id, token_hash: str, csrf_token: str, expires_at: datetime
) -> None:
    await pool.execute(
        "INSERT INTO sessions (user_id, token_hash, csrf_token, expires_at) VALUES ($1, $2, $3, $4)",
        user_id, token_hash, csrf_token, expires_at,
    )


async def find_active_session(pool: asyncpg.Pool, token_hash: str) -> asyncpg.Record | None:
    return await pool.fetchrow(
        """
        SELECT s.id AS session_id, s.csrf_token, s.expires_at, u.id AS user_id, u.username
        FROM sessions s JOIN users u ON u.id = s.user_id
        WHERE s.token_hash = $1 AND s.revoked_at IS NULL AND s.expires_at > now()
        """,
        token_hash,
    )


async def revoke_session(pool: asyncpg.Pool, token_hash: str) -> None:
    await pool.execute(
        "UPDATE sessions SET revoked_at = now() WHERE token_hash = $1 AND revoked_at IS NULL",
        token_hash,
    )
