import secrets

from fastapi import Depends, Request

from app.auth.sessions import CurrentUser, require_user
from app.config import get_settings
from app.errors import forbidden

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def origin_allowed(origin: str | None) -> bool:
    return origin is not None and origin in get_settings().origins


async def require_user_csrf(request: Request, user: CurrentUser = Depends(require_user)) -> CurrentUser:
    """Authentifie puis, pour les méthodes modifiantes, vérifie Origin et jeton CSRF."""
    if request.method in UNSAFE_METHODS:
        if not origin_allowed(request.headers.get("origin")):
            raise forbidden("Origine non autorisée")
        sent = request.headers.get("x-csrf-token", "")
        if not secrets.compare_digest(sent, user.csrf_token):
            raise forbidden("Jeton CSRF invalide")
    return user
