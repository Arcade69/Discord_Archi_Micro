import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from app.observability import REQUEST_ID_HEADER, get_request_id

logger = logging.getLogger("core.errors")


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


ERROR_RESPONSES = {
    status: {"model": ErrorResponse}
    for status in (400, 401, 403, 404, 405, 409, 422, 500, 503)
}


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message


def not_found(message: str = "Ressource introuvable") -> AppError:
    return AppError(404, "not_found", message)


def forbidden(message: str = "Accès refusé") -> AppError:
    return AppError(403, "forbidden", message)


def unauthorized(message: str = "Authentification requise") -> AppError:
    return AppError(401, "unauthenticated", message)


def _body(request: Request, code: str, message: str) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": get_request_id() or getattr(request.state, "request_id", None),
        }
    }


def conflict(code: str, message: str) -> AppError:
    return AppError(409, code, message)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        return JSONResponse(_body(request, exc.code, exc.message), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return JSONResponse(_body(request, "validation_error", "Requête invalide"), status_code=422)

    @app.exception_handler(HTTPException)
    async def _http_error(request: Request, exc: HTTPException):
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
        return JSONResponse(_body(request, code, message), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unexpected_error(request: Request, exc: Exception):
        logger.error(
            "Erreur non traitée pour %s %s",
            request.method,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        return JSONResponse(
            _body(request, "internal_server_error", "Erreur interne du service"),
            status_code=500,
            headers={REQUEST_ID_HEADER: request.state.request_id},
        )
