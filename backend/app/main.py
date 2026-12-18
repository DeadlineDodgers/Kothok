"""FastAPI application factory and health endpoint."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import RequestIDMiddleware, configure_logging
from app.modules.agents.router import router as agents_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.service import CSRFMiddleware
from app.modules.conversations.ws import router as chat_router
from app.modules.sources.router import router as sources_router
from app.modules.workspaces.router import router as workspaces_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(log_level=cfg.log_level, app_env=cfg.app_env)

    application = FastAPI(
        title="Kothok API",
        version="0.1.0",
        docs_url="/docs" if cfg.app_env != "production" else None,
        redoc_url=None,
    )
    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: settings

    application.add_middleware(RequestIDMiddleware)
    application.add_middleware(CSRFMiddleware)
    # The dashboard runs on another origin and sends the session cookie.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_url],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token"],
    )
    register_exception_handlers(application)
    application.include_router(agents_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(workspaces_router, prefix="/api/v1")
    application.include_router(chat_router, prefix="/api/v1")
    application.include_router(sources_router, prefix="/api/v1")

    @application.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok", "env": cfg.app_env}

    return application


app = create_app()
