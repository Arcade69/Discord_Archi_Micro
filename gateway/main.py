import asyncio
import logging
import os
import re
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from google.auth.transport import requests as g_requests
from google.oauth2 import id_token
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from websockets.asyncio.client import connect as ws_connect
from websockets.exceptions import ConnectionClosed

import health
from observability import REQUEST_ID_HEADER, RequestContextMiddleware, get_request_id, setup_logging

CORE_URL = os.getenv("CORE_URL", "http://core:8000")
REALTIME_URL = os.getenv("REALTIME_URL", "http://realtime:8000")
FIREBASE_PROJECT_ID = os.environ["FIREBASE_PROJECT_ID"]
# Origines du front autorisées, séparées par des virgules
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

WS_AUTH_TIMEOUT = 10  # secondes laissées au client pour envoyer son jeton

# Seule route accessible sans token : vérifier qu'un pseudo est libre avant l'inscription.
PUBLIC_ROUTE = re.compile(r"usernames/[^/]+/available")

setup_logging("gateway", os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("gateway")

core = httpx.AsyncClient(base_url=CORE_URL, timeout=10.0)
realtime = httpx.AsyncClient(base_url=REALTIME_URL, timeout=10.0)


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


ERROR_RESPONSES = {
    status: {"model": ErrorResponse}
    for status in (400, 401, 403, 404, 405, 409, 422, 500, 502, 503)
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    health.install_sigterm_hook()
    try:
        yield
    finally:
        health.state.shutting_down = True
        await core.aclose()
        await realtime.aclose()


async def _check_alive(client: httpx.AsyncClient) -> None:
    # On teste la liveness (/health) des services en aval, pas leur readiness :
    # sinon une panne de Redis rendrait toute la chaîne « non prête » en cascade.
    (await client.get("/health", timeout=health.CHECK_TIMEOUT)).raise_for_status()


async def _check_core() -> None:
    await _check_alive(core)


async def _check_realtime() -> None:
    await _check_alive(realtime)


app = FastAPI(title="Gateway", lifespan=lifespan)
# Le navigateur ne parle qu'à la Gateway : c'est donc ici qu'on gère le CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", REQUEST_ID_HEADER],
    expose_headers=[REQUEST_ID_HEADER],  # lisible par le front pour un rapport de bug
)
# Ajouté en dernier = exécuté en premier : le request_id existe pour toute la requête.
app.add_middleware(RequestContextMiddleware)

# Sert à télécharger les certificats publics de Google (mis en cache ensuite).
_google_request = g_requests.Request()


def error(
    status: int, code: str, message: str, request: Request | None = None
) -> JSONResponse:
    request_id = get_request_id() or (
        getattr(request.state, "request_id", None) if request else None
    )
    headers = None
    if request is not None and request_id is not None:
        headers = {REQUEST_ID_HEADER: request_id}
        origin = request.headers.get("origin")
        if origin in ALLOWED_ORIGINS:
            headers.update(
                {
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Expose-Headers": REQUEST_ID_HEADER,
                    "Vary": "Origin",
                }
            )
    return JSONResponse(
        {
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
        status_code=status,
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error(422, "validation_error", "Requête invalide")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    codes = {
        400: "bad_request",
        401: "unauthenticated",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        422: "validation_error",
    }
    code = codes.get(exc.status_code, "http_error")
    message = {
        404: "Ressource introuvable",
        405: "Méthode non autorisée",
    }.get(exc.status_code, str(exc.detail))
    return error(exc.status_code, code, message)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error(
        "Erreur non traitée pour %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return error(
        500,
        "internal_server_error",
        "Erreur interne de la Gateway",
        request=request,
    )


def proxy_response(resp: httpx.Response, service: str) -> Response:
    if resp.status_code >= 400:
        try:
            detail = resp.json()
            upstream_error = detail.get("error") if isinstance(detail, dict) else None
        except ValueError:
            upstream_error = None

        if (
            isinstance(upstream_error, dict)
            and isinstance(upstream_error.get("code"), str)
            and isinstance(upstream_error.get("message"), str)
        ):
            return error(
                resp.status_code,
                upstream_error["code"],
                upstream_error["message"],
            )

        fallback_codes = {
            400: "bad_request",
            401: "unauthenticated",
            403: "forbidden",
            404: "not_found",
            405: "method_not_allowed",
            409: "conflict",
            422: "validation_error",
            500: "internal_server_error",
            502: f"{service.lower()}_unavailable",
            503: f"{service.lower()}_unavailable",
        }
        fallback_messages = {
            404: "Ressource introuvable",
            422: "Requête invalide",
            502: "Service indisponible",
            503: "Service temporairement indisponible",
        }
        return error(
            resp.status_code,
            fallback_codes.get(resp.status_code, "upstream_error"),
            fallback_messages.get(resp.status_code, "Erreur du service en aval"),
        )

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers={
            key: value
            for key, value in resp.headers.items()
            if key.lower()
            not in ("content-length", "transfer-encoding", "connection", "x-request-id")
        },
    )


def verify_token(token: str) -> dict | None:
    """Vérifie le jeton Firebase (signature, émetteur, audience, expiration).

    Aucune clé secrète n'est nécessaire : seuls les certificats publics de Google servent.
    """
    try:
        claims = id_token.verify_firebase_token(token, _google_request, audience=FIREBASE_PROJECT_ID)
        if not claims:
            return None
        claims["uid"] = claims["sub"]  # le reste du code lit user["uid"]
        return claims
    except Exception as exc:
        # Seulement le type d'erreur : certains messages de google-auth recopient le jeton.
        logger.warning("token refusé : %s", type(exc).__name__)
        return None


def identity_headers(user: dict) -> dict:
    # Seul l'uid est transmis : aucune donnée personnelle (email, nom) ne circule.
    return {"X-User-Id": user["uid"], REQUEST_ID_HEADER: get_request_id() or ""}


# /health (liveness) et /ready (readiness : Core et Realtime joignables).
# Déclarées avant le proxy, sinon elles seraient relayées vers Core.
app.include_router(health.build_router({"core": _check_core, "realtime": _check_realtime}))


# ---------- WebSocket : relayé vers Realtime ----------

@app.websocket("/ws")
async def ws_relay(ws: WebSocket):
    if ws.headers.get("origin") not in ALLOWED_ORIGINS:
        await ws.close(code=4403)
        return
    await ws.accept()

    # Un navigateur ne peut pas ajouter d'en-tête Authorization à un WebSocket :
    # le premier message doit être {"type": "auth", "token": "<jeton Firebase>"}.
    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=WS_AUTH_TIMEOUT)
    except (asyncio.TimeoutError, WebSocketDisconnect, ValueError):
        await ws.close(code=4401)
        return
    token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
    user = await asyncio.to_thread(verify_token, token) if isinstance(token, str) else None
    if user is None:
        await ws.close(code=4401)
        return

    upstream_url = REALTIME_URL.replace("http", "ws", 1) + "/ws"
    try:
        async with ws_connect(upstream_url, additional_headers=identity_headers(user)) as upstream:
            await ws.send_json({"type": "authenticated"})
            await _pipe(ws, upstream)
    except WebSocketDisconnect:
        # Le navigateur peut fermer la connexion avant de recevoir le message
        # d'authentification, notamment lors de la fin d'une inscription.
        return
    except (OSError, ConnectionClosed):
        await _safe_close(ws, 1013)  # Realtime indisponible : réessayer plus tard


async def _pipe(ws: WebSocket, upstream) -> None:
    """Recopie les messages dans les deux sens jusqu'à ce qu'un des deux côtés ferme."""

    async def client_to_upstream():
        while True:
            await upstream.send(await ws.receive_text())

    async def upstream_to_client():
        async for message in upstream:
            await ws.send_text(message)

    tasks = [asyncio.create_task(client_to_upstream()), asyncio.create_task(upstream_to_client())]
    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    # Si Realtime a fermé avec un code utile au client, on le transmet : 4401, 4408…,
    # et 1001/1012/1013 (Realtime s'arrête ou redémarre : le client doit se reconnecter).
    close_code = upstream.close_code or 1000
    code = close_code if close_code >= 4000 or close_code in (1001, 1012, 1013) else 1000
    await upstream.close()
    await _safe_close(ws, code)


async def _safe_close(ws: WebSocket, code: int) -> None:
    try:
        await ws.close(code=code)
    except (RuntimeError, WebSocketDisconnect):
        pass  # le client est déjà parti


# ---------- HTTP : présence vers Realtime, le reste vers Core ----------

@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    responses=ERROR_RESPONSES,
)
async def proxy(path: str, request: Request):
    # Les routes internes ne sont jamais accessibles depuis l'extérieur.
    first_segment = path.strip("/").split("/", 1)[0].lower()
    if first_segment == "internal":
        return error(404, "not_found", "Ressource introuvable")

    public = request.method == "GET" and PUBLIC_ROUTE.fullmatch(path) is not None

    # Les en-têtes X-User-* envoyés par le client sont supprimés : seule la Gateway
    # a le droit de les définir.
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "authorization", "x-request-id") and not k.lower().startswith("x-user-")}
    headers[REQUEST_ID_HEADER] = get_request_id()  # même identifiant dans Core / Realtime

    if not public:
        auth_header = request.headers.get("authorization", "")
        if not auth_header.startswith("Bearer "):
            return error(401, "unauthenticated", "Jeton manquant")
        user = await asyncio.to_thread(verify_token, auth_header.removeprefix("Bearer "))
        if user is None:
            return error(401, "unauthenticated", "Jeton invalide ou expiré")
        headers.update(identity_headers(user))

    target, name = (realtime, "REALTIME") if path == "presence" else (core, "CORE")

    try:
        resp = await target.request(request.method, f"/{path}", params=request.query_params,
                                    headers=headers, content=await request.body())
    except httpx.RequestError:
        return error(502, f"{name.lower()}_unavailable", "Service indisponible")
    return proxy_response(resp, name)