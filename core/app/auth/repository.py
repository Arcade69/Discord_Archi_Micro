import asyncpg

from app.errors import conflict


async def get_by_firebase_uid(pool: asyncpg.Pool, firebase_uid: str) -> asyncpg.Record | None:
    return await pool.fetchrow("SELECT id, username FROM users WHERE firebase_uid = $1", firebase_uid)


async def username_exists(pool: asyncpg.Pool, username: str) -> bool:
    return await pool.fetchval(
        "SELECT EXISTS (SELECT 1 FROM users WHERE lower(username) = lower($1))", username
    )


async def create_user(pool: asyncpg.Pool, firebase_uid: str, username: str) -> asyncpg.Record:
    try:
        return await pool.fetchrow(
            "INSERT INTO users (firebase_uid, username) VALUES ($1, $2) RETURNING id, username",
            firebase_uid, username,
        )
    except asyncpg.UniqueViolationError as exc:
        if exc.constraint_name == "users_username_lower_idx":
            raise conflict("username_taken", "This username is already taken")
        raise conflict("already_registered", "This account is already registered")

async def update_username(pool: asyncpg.Pool, user_id, username: str) -> asyncpg.Record:
    try:
        return await pool.fetchrow(
            "UPDATE users SET username = $1 WHERE id = $2 RETURNING id, username",
            username, user_id,
        )
    except asyncpg.UniqueViolationError:
        raise conflict("username_taken", "This username is already taken")