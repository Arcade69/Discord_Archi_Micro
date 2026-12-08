import asyncio
import secrets
from urllib.parse import urlencode

import httpx
import jwt
from jwt import PyJWKClient

from app.config import Settings
from app.errors import AppError

_discovery: dict | None = None
_jwk_client: PyJWKClient | None = None


async def _get_discovery(settings: Settings) -> dict:
    global _discovery
    if _discovery is None:
        url = settings.oidc_issuer.rstrip("/") + "/.well-known/openid-configuration"
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            _discovery = resp.json()
    return _discovery


async def build_authorization_url(settings: Settings) -> tuple[str, str, str]:
    """Retourne (url, state, nonce)."""
    meta = await _get_discovery(settings)
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    params = {
        "response_type": "code",
        "client_id": settings.oidc_client_id,
        "redirect_uri": settings.oidc_redirect_uri,
        "scope": "openid profile",
        "state": state,
        "nonce": nonce,
    }
    return f"{meta['authorization_endpoint']}?{urlencode(params)}", state, nonce


async def exchange_code(settings: Settings, code: str, nonce: str) -> dict:
    """Échange le code et retourne les claims validés de l'id_token."""
    global _jwk_client
    meta = await _get_discovery(settings)
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            meta["token_endpoint"],
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": settings.oidc_redirect_uri,
                "client_id": settings.oidc_client_id,
                "client_secret": settings.oidc_client_secret,
            },
        )
    if resp.status_code != 200:
        raise AppError(401, "oidc_failed", "Échec de l'authentification")
    id_token = resp.json().get("id_token")
    if not id_token:
        raise AppError(401, "oidc_failed", "Échec de l'authentification")

    if _jwk_client is None:
        _jwk_client = PyJWKClient(meta["jwks_uri"])
    try:
        key = await asyncio.to_thread(_jwk_client.get_signing_key_from_jwt, id_token)
        claims = jwt.decode(
            id_token,
            key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.oidc_client_id,
            issuer=meta["issuer"],
        )
    except jwt.PyJWTError:
        raise AppError(401, "oidc_failed", "Échec de l'authentification")
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise AppError(401, "oidc_failed", "Échec de l'authentification")
    return claims
