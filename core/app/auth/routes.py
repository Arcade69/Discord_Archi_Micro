import secrets

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.auth import oidc, repository
from app.auth.security import require_user_csrf
from app.auth.sessions import SESSION_COOKIE, CurrentUser, create_session, require_user, revoke
from app.config import get_settings
from app.database.connection import get_pool
from app.errors import AppError

router = APIRouter(prefix="/auth", tags=["auth"])

STATE_COOKIE = "oidc_state"


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="oidc-state")


@router.get("/login")
async def login():
    settings = get_settings()
    url, state, nonce = await oidc.build_authorization_url(settings)
    response = RedirectResponse(url)
    response.set_cookie(
        STATE_COOKIE, _serializer().dumps({"s": state, "n": nonce}),
        max_age=600, httponly=True, secure=settings.cookie_secure, samesite="lax",
    )
    return response


@router.get("/callback")
async def callback(request: Request, code: str = "", state: str = ""):
    settings = get_settings()
    try:
        data = _serializer().loads(request.cookies.get(STATE_COOKIE, ""), max_age=600)
    except BadSignature:
        raise AppError(400, "invalid_state", "État de connexion invalide")
    if not code or not secrets.compare_digest(state, data["s"]):
        raise AppError(400, "invalid_state", "État de connexion invalide")

    claims = await oidc.exchange_code(settings, code, data["n"])
    username = claims.get("preferred_username") or claims.get("name") or claims["sub"]
    pool = get_pool(request)
    user = await repository.upsert_user(pool, claims["iss"], claims["sub"], str(username)[:100])
    token, _ = await create_session(pool, user["id"])

    response = RedirectResponse(settings.frontend_url)
    response.delete_cookie(STATE_COOKIE)
    response.set_cookie(
        SESSION_COOKIE, token, max_age=settings.session_ttl_seconds,
        httponly=True, secure=settings.cookie_secure, samesite="lax",
    )
    return response


@router.get("/me")
async def me(user: CurrentUser = Depends(require_user)):
    return {"id": str(user.id), "username": user.username, "csrf_token": user.csrf_token}


@router.post("/logout", status_code=204)
async def logout(request: Request, _: CurrentUser = Depends(require_user_csrf)):
    await revoke(get_pool(request), request.cookies.get(SESSION_COOKIE))
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE)
    return response
