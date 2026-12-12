"""Logs JSON et identifiant de requête (US-33).

Ce fichier est identique dans core, gateway et realtime.

- Chaque ligne de log est un objet JSON (ts, level, service, logger, msg, request_id…),
  qu'un outil comme Loki ou `jq` peut filtrer sans expression régulière.
- Chaque requête porte un identifiant de corrélation `request_id` : repris de l'en-tête
  X-Request-ID s'il est valide, sinon créé (en pratique par la Gateway, premier service
  traversé). Il est rangé dans une ContextVar, et un filtre de logging l'ajoute à toutes
  les lignes écrites pendant la requête, sans avoir à le passer de fonction en fonction.
  La Gateway le transmet à Core et Realtime, Core le met dans les événements Redis :
  on suit ainsi une requête d'un service à l'autre avec un seul identifiant.
- On ne logge jamais de jeton, de cookie, de corps de requête (contenu des messages)
  ni de query string : seulement la méthode, le chemin, le statut et la durée.
"""

import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

REQUEST_ID_HEADER = "X-Request-ID"
# Un X-Request-ID venu de l'extérieur n'est accepté que s'il est court et sans caractère
# spécial : sinon un client pourrait injecter de fausses lignes dans les logs.
_VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
# Sondes appelées toutes les 5 s par Docker : loguées en DEBUG pour ne pas noyer le reste.
_QUIET_PATHS = {"/health", "/ready", "/health/live", "/health/ready"}
# Champs facultatifs ajoutés avec logger.info(..., extra={...})
_EXTRA_FIELDS = ("method", "path", "status", "duration_ms", "close_code")

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("request")


def get_request_id() -> str | None:
    return request_id_var.get()


def clean_request_id(value: str | None) -> str:
    """Garde l'identifiant reçu s'il est valide, sinon en crée un nouveau."""
    if value and _VALID_REQUEST_ID.fullmatch(value):
        return value
    return uuid.uuid4().hex


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "service": self.service,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", None),
        }
        for field in _EXTRA_FIELDS:
            if hasattr(record, field):
                entry[field] = getattr(record, field)
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


def setup_logging(service: str, level: str = "INFO") -> None:
    """Remplace la configuration par défaut : une seule sortie (stdout), en JSON."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    handler.addFilter(RequestIdFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    # Les logs d'uvicorn passent par le même format ; son access log est remplacé
    # par notre ligne « request », qui porte le request_id et la durée.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True
    # httpx logge chaque URL appelée (avec la query string) : inutile ici.
    logging.getLogger("httpx").setLevel(logging.WARNING)


class RequestContextMiddleware:
    """Middleware ASGI (HTTP et WebSocket) : fixe le request_id, le renvoie dans la
    réponse (en-tête X-Request-ID) et écrit une ligne de log par requête."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        incoming = headers.get(REQUEST_ID_HEADER.lower().encode(), b"").decode("latin-1")
        request_id = clean_request_id(incoming)
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        status = 500
        close_code = None

        async def send_with_request_id(message):
            nonlocal status, close_code
            if message["type"] == "http.response.start":
                status = message["status"]
                message = {**message, "headers": [
                    *message.get("headers", []), (b"x-request-id", request_id.encode()),
                ]}
            elif message["type"] == "websocket.close":
                close_code = message.get("code", 1000)
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 1)
            path = scope["path"]  # sans la query string
            if scope["type"] == "http":
                level = logging.DEBUG if path in _QUIET_PATHS and status < 400 else logging.INFO
                logger.log(level, "%s %s %s", scope["method"], path, status, extra={
                    "method": scope["method"], "path": path, "status": status, "duration_ms": duration_ms,
                })
            else:
                logger.info("websocket %s fermé", path, extra={
                    "path": path, "close_code": close_code, "duration_ms": duration_ms,
                })
            request_id_var.reset(token)
