from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.observability import get_request_id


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
    return AppError(401, "unauthorized", message)


def _body(request: Request, code: str, message: str) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "request_id": get_request_id(),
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
