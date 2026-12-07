import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID

import asyncpg
from fastapi import Request

from app.auth import repository
from app.config import get_settings
from app.database.connection import get_pool
from app.errors import unauthorized

SESSION_COOKIE = "session"


@dataclass
class CurrentUser:
    id: UUID
    username: str
    csrf_token: str


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create_session(pool: asyncpg.Pool, user_id: UUID) -> tuple[str, str]:
    """Retourne (jeton de session, jeton CSRF). Seul le hachage du jeton est stocké."""
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(seconds=get_settings().session_ttl_seconds)
    await repository.insert_session(pool, user_id, _hash(token), csrf, expires)
    return token, csrf


async def authenticate_token(pool: asyncpg.Pool, token: str | None) -> CurrentUser | None:
    if not token:
        return None
    row = await repository.find_active_session(pool, _hash(token))
    if row is None:
        return None
    return CurrentUser(id=row["user_id"], username=row["username"], csrf_token=row["csrf_token"])


async def revoke(pool: asyncpg.Pool, token: str | None) -> None:
    if token:
        await repository.revoke_session(pool, _hash(token))


async def require_user(request: Request) -> CurrentUser:
    user = await authenticate_token(get_pool(request), request.cookies.get(SESSION_COOKIE))
    if user is None:
        raise unauthorized()
    return user
