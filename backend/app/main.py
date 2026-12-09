"""Application factory. ``uvicorn app.main:app_factory --factory`` serves the API on port 8000 (NFR9.3).

Everything that touches the outside world (database, clock, mail, AI provider, file store) is built
here and kept on ``app.state`` so tests can inject doubles and nothing is imported as a global.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.platform.context import Clock, utc_now
from app.platform.db import Database, create_database
from app.platform.logging import configure_logging
from app.platform.pipeline import health_router, install_pipeline
from app.routers_registry import all_routers
from app.settings import Settings, load_settings


def create_app(
    settings: Settings | None = None,
    *,
    db: Database | None = None,
    clock: Clock = utc_now,
    **services: object,
) -> FastAPI:
    """Build the app. ``services`` may carry ``mail``, ``extractor`` and ``store`` doubles."""
    settings = settings or load_settings()
    app = FastAPI(title="DueFlow API", version="1.0.0", docs_url="/docs", redoc_url=None)
    app.state.settings = settings
    app.state.db = db or create_database(settings)
    app.state.clock = clock
    from app.services import build_services

    build_services(app, settings, services)
    install_pipeline(app)
    if settings.cors_origins:  # exact origins with credentials, no wildcard (NFR2.14)
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key", "X-Request-Id"],
        )
    app.include_router(health_router)
    for router in all_routers():
        app.include_router(router, prefix="/v1")
    return app


def app_factory() -> FastAPI:  # pragma: no cover - used by `uvicorn app.main:app_factory --factory`
    configure_logging()
    return create_app()
