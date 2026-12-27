"""Request pipeline: request id, error envelope, security headers, health (NFR12.3, NFR12.4, SD pipeline).

Every error leaves as ``{"error": {code, message, details?, requestId}}`` with no stack trace and no
submitted text. Unexpected exceptions become a generic 500 and the exception type goes to the log only.
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.logging import log_error, log_event

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

# Nothing of DueFlow may be shown inside another site, where a click could be meant for something
# else. Links in mails carry a token, so other sites are told our address without the path.
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


def request_id_of(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = request_id_of(request)
    body: dict[str, Any] = {"error": {"code": code, "message": message, "requestId": request_id}}
    if details:
        body["error"]["details"] = details
    response = JSONResponse(body, status_code=status, headers=headers)
    response.headers["X-Request-Id"] = request_id
    return response


async def _app_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)
    return error_response(request, exc.status, exc.code, exc.message, exc.details, exc.headers)


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    fields = sorted(
        {".".join(str(p) for p in e["loc"] if p != "body") or "body" for e in exc.errors()}
    )
    return error_response(
        request, 422, "validation_failed", "Some values are not valid.", {"fields": fields}
    )


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    if exc.status_code in (404, 405):
        return error_response(request, 404, "not_found", "That page or record was not found.")
    return error_response(
        request, exc.status_code, "server_error", "The request could not be completed."
    )


async def _database_down(request: Request, _exc: Exception) -> JSONResponse:
    log_error(
        "database_unavailable", request_id=request_id_of(request), error_kind="OperationalError"
    )
    return error_response(request, 503, "server_error", "The service is temporarily unavailable.")


async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
    log_error(
        "unhandled_exception", request_id=request_id_of(request), error_kind=type(exc).__name__
    )
    return error_response(
        request, 500, "server_error", "Something went wrong. Quote the request id to support."
    )


def install_pipeline(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(OperationalError, _database_down)
    app.add_exception_handler(Exception, _unexpected)

    @app.middleware("http")
    async def request_pipeline(request: Request, call_next: Any) -> Response:
        supplied = request.headers.get("x-request-id", "")
        request.state.request_id = supplied if _REQUEST_ID.match(supplied) else str(uuid.uuid4())
        started = time.perf_counter()
        response: Response = await call_next(request)
        response.headers["X-Request-Id"] = request.state.request_id
        response.headers.update(SECURITY_HEADERS)
        if request.url.path.startswith("/v1"):
            response.headers["Cache-Control"] = "no-store"
        route = request.scope.get("route")
        log_event(
            "request_finished",
            request_id=request.state.request_id,
            route=getattr(route, "name", "unmatched"),
            method=request.method,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return response


health_router = APIRouter()


@health_router.get("/health", name="health", include_in_schema=False)
def health(request: Request) -> JSONResponse:
    """Up and the database reachable (one ``SELECT 1``, 2-second limit); exposes no data."""
    db: Database = request.app.state.db
    try:
        with db.engine.connect() as conn:
            conn.exec_driver_sql("set local statement_timeout = 2000")
            conn.exec_driver_sql("select 1")
    except Exception:
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
