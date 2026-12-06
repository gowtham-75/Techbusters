"""Exception handlers producing the consistent error envelope {error:{code,message,details}, request_id}."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.security import mask_data

logger = get_logger(__name__)

_HTTP_CODES = {400: "BAD_REQUEST", 401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED",
               409: "CONFLICT", 413: "PAYLOAD_TOO_LARGE", 415: "UNSUPPORTED_MEDIA_TYPE", 422: "VALIDATION_FAILED",
               429: "RATE_LIMITED"}


def request_id_of(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def envelope(request: Request, status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    return JSONResponse(status_code=status,
                        content={"error": {"code": code, "message": message, "details": mask_data(details)},
                                 "request_id": request_id_of(request)})


def _too_large(request: Request) -> bool:
    return bool(getattr(request.state, "body_too_large", False))


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        level = logger.error if exc.status_code >= 500 else logger.info
        level("Request failed", extra={"code": exc.code, "status": exc.status_code, "path": request.url.path,
                                       "request_id": request_id_of(request)})
        return envelope(request, exc.status_code, str(exc.code).upper(), exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        if _too_large(request):
            return envelope(request, 413, "PAYLOAD_TOO_LARGE", "Request body is too large")
        details = [{"loc": [str(p) for p in err.get("loc", [])], "msg": err.get("msg"), "type": err.get("type")}
                   for err in exc.errors()]
        return envelope(request, 422, "VALIDATION_FAILED", "The request is invalid", details)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if _too_large(request):
            return envelope(request, 413, "PAYLOAD_TOO_LARGE", "Request body is too large")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return envelope(request, exc.status_code, _HTTP_CODES.get(exc.status_code, "HTTP_ERROR"), message)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        if _too_large(request):
            return envelope(request, 413, "PAYLOAD_TOO_LARGE", "Request body is too large")
        logger.exception("Unhandled error", extra={"path": request.url.path, "request_id": request_id_of(request)})
        return envelope(request, 500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
