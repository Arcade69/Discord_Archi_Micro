from dataclasses import dataclass
from uuid import UUID

from fastapi import Request, WebSocket

from app.auth import repository
from app.database.connection import get_pool
from app.errors import unauthorized


@dataclass
class CurrentUser:
    id: UUID
    username: str


async def user_from_headers(conn: Request | WebSocket) -> CurrentUser | None:
    """Lit l'identité vérifiée par la Gateway et crée l'utilisateur à sa première visite."""
    uid = conn.headers.get("x-user-id")
    if not uid:
        return None
    email = conn.headers.get("x-user-email") or None
    name = conn.headers.get("x-user-name") or (email.split("@")[0] if email else uid)
    row = await repository.get_or_create_user(get_pool(conn), uid, name[:100], email)
    return CurrentUser(id=row["id"], username=row["username"])


async def require_user(request: Request) -> CurrentUser:
    user = await user_from_headers(request)
    if user is None:
        raise unauthorized()
    return user