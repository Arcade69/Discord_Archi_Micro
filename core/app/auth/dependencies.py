from dataclasses import dataclass
from uuid import UUID

from fastapi import Request, WebSocket

from app.auth import repository
from app.database.connection import get_pool
from app.errors import AppError, unauthorized


@dataclass
class CurrentUser:
    id: UUID
    username: str


def firebase_uid(conn: Request | WebSocket) -> str | None:
    """Identity check by gateway."""
    return conn.headers.get("x-user-id") or None


async def user_from_headers(conn: Request | WebSocket) -> CurrentUser | None:
    uid = firebase_uid(conn)
    if uid is None:
        return None
    row = await repository.get_by_firebase_uid(get_pool(conn), uid)
    return CurrentUser(id=row["id"], username=row["username"]) if row else None


async def require_user(request: Request) -> CurrentUser:
    if firebase_uid(request) is None:
        raise unauthorized()
    user = await user_from_headers(request)
    if user is None:
        raise AppError(403, "not_registered", "Inscription non terminée")
    return user