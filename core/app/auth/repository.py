import asyncpg


async def get_or_create_user(
    pool: asyncpg.Pool, firebase_uid: str, username: str, email: str | None
) -> asyncpg.Record:
    row = await pool.fetchrow("SELECT id, username FROM users WHERE firebase_uid = $1", firebase_uid)
    if row is not None:
        return row
    row = await pool.fetchrow(
        """
        INSERT INTO users (firebase_uid, username, email) VALUES ($1, $2, $3)
        ON CONFLICT (firebase_uid) DO NOTHING
        RETURNING id, username
        """,
        firebase_uid, username, email,
    )
    if row is None:
        # Créé au même moment par une autre requête : on le relit.
        row = await pool.fetchrow("SELECT id, username FROM users WHERE firebase_uid = $1", firebase_uid)
    return row