import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from observability import REQUEST_ID_HEADER, get_request_id

logger = logging.getLogger("realtime.errors")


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


def _body(code: str, message: str, request: Request | None = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": get_request_id()
            or (getattr(request.state, "request_id", None) if request else None),
        }
    }


def error_response(
    status: int, code: str, message: str, request: Request | None = None
) -> JSONResponse:
    return JSONResponse(_body(code, message, request), status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        return error_response(422, "validation_error", "Requête invalide")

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
        return error_response(exc.status_code, code, message)

    @app.exception_handler(Exception)
    async def _unexpected_error(request: Request, exc: Exception):
        logger.error(
            "Erreur non traitée pour %s %s",
            request.method,
            request.url.path,
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        request_id = request.state.request_id
        return JSONResponse(
            _body("internal_server_error", "Erreur interne du service", request),
            status_code=500,
            headers={REQUEST_ID_HEADER: request_id},
        )
