"""FastAPI application factory. Run with: uvicorn app.main:app --port 8000"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.errors import envelope, install_error_handlers
from app.api.middleware import BodySizeLimitMiddleware, RateLimitMiddleware, RequestIdMiddleware
from app.api.routes.v1 import router as v1_router
from app.core.config import PROJECT_DIR, Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.services.container import Container, build_container

logger = get_logger(__name__)


def _static_dir(settings: Settings) -> Path | None:
    candidate = Path(settings.static_dir) if settings.static_dir else PROJECT_DIR / "frontend" / "dist"
    return candidate if (candidate / "index.html").is_file() else None


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if getattr(app.state, "container", None) is None:
            app.state.container = build_container(settings)
        logger.info("Sandesh Saathi API started", extra={"providers": app.state.container.providers,
                                                          "environment": settings.environment})
        try:
            yield
        finally:
            if container is None:
                app.state.container.close()

    app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan,
                  description="Agentic message assistant. Side effects are simulated and always require human approval.",
                  docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
    app.state.container = container
    install_error_handlers(app)
    app.include_router(v1_router)

    # Middleware order: last added runs first (outermost).
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH"], allow_headers=["Content-Type", "X-Request-ID"],
                       expose_headers=["X-Request-ID", "Retry-After"])
    app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(RequestIdMiddleware)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=(self)")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    static = _static_dir(settings)
    if static is not None:
        assets = static / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")
        index = static / "index.html"
        root = static.resolve()

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa(full_path: str, request: Request):  # type: ignore[no-untyped-def]
            if full_path.startswith("api/") or full_path == "api":
                return envelope(request, 404, "NOT_FOUND", "Not found")
            candidate = (static / full_path).resolve()
            if full_path and candidate.is_file() and root in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(index)

        logger.info("Serving frontend", extra={"static_dir": str(static)})
    return app


app = create_app()
