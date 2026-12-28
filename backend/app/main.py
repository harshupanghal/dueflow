"""Application factory. ``uvicorn app.main:app_factory --factory`` serves the API on port 8000 (NFR9.3).

Everything that touches the outside world (database, clock, mail, AI provider, file store) is built
here and kept on ``app.state`` so tests can inject doubles and nothing is imported as a global.

When ``frontend/dist`` exists (a production image; never built by ``scripts/demo.sh`` or the tests),
the built web app is served from the same origin as the API, because the session cookie is
``credentials: 'same-origin'`` (``frontend/src/api/client.ts``) and would not be sent cross-origin.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.platform.context import Clock, utc_now
from app.platform.db import Database, create_database
from app.platform.logging import configure_logging
from app.platform.pipeline import health_router, install_pipeline
from app.routers_registry import all_routers
from app.settings import Settings, load_settings

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
TEXT_BYTES = 1024 * 1024  # of a request; the routes that take files say so themselves
_GOOGLE = "https://accounts.google.com/gsi/"
# What the web pages may load: their own files, Google's sign-in button, and Google's window for
# choosing a file from Drive. Styles are written into the page while it runs (MUI), so those cannot
# be limited to files.
PAGE_POLICY = "; ".join(
    [
        "default-src 'self'",
        f"script-src 'self' {_GOOGLE}client https://apis.google.com",
        f"style-src 'self' 'unsafe-inline' {_GOOGLE}style",
        "img-src 'self' data:",
        f"connect-src 'self' {_GOOGLE} https://www.googleapis.com/drive/v3/files/",
        f"frame-src {_GOOGLE} https://docs.google.com",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
)
_RESERVED_PREFIXES = ("v1/", "docs", "openapi.json", "health")


def create_app(
    settings: Settings | None = None,
    *,
    db: Database | None = None,
    clock: Clock = utc_now,
    **services: object,
) -> FastAPI:
    """Build the app. ``services`` may carry ``mail``, ``extractor`` and ``store`` doubles."""
    settings = settings or load_settings()
    local = settings.environment == "local"  # the API's own pages are for people who build it
    app = FastAPI(
        title="DueFlow API",
        version="1.0.0",
        docs_url="/docs" if local else None,
        openapi_url="/openapi.json" if local else None,
        redoc_url=None,
        max_body_size=TEXT_BYTES,
    )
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
    if FRONTEND_DIST.is_dir():
        app.mount(
            "/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="frontend-assets"
        )

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_frontend(full_path: str) -> FileResponse:
            """Any route the API itself did not match: the SPA's own router handles it client-side."""
            if full_path.startswith(_RESERVED_PREFIXES):
                raise HTTPException(status_code=404)
            return FileResponse(
                FRONTEND_DIST / "index.html", headers={"Content-Security-Policy": PAGE_POLICY}
            )

    return app


def app_factory() -> FastAPI:  # pragma: no cover - used by `uvicorn app.main:app_factory --factory`
    configure_logging()
    return create_app()
