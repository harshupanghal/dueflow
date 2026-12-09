"""Request dependencies shared by every router: session load, CSRF check and Origin check (BR1.4, BR1.5).

``Authed`` is the signed-in context for authenticated routes; on POST, PUT, PATCH and DELETE it also
requires a matching ``X-CSRF-Token``. ``origin_checked`` guards the pre-session routes (sign-up,
sign-in, verify-email), which have no session to carry a token.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.identity import security as sec
from app.identity import service as identity
from app.identity.service import AuthContext
from app.platform.context import Clock
from app.platform.db import Database
from app.platform.deps import get_clock, get_db, get_settings
from app.platform.errors import forbidden
from app.platform.pipeline import request_id_of
from app.settings import Settings

MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})

DbDep = Annotated[Database, Depends(get_db)]
ClockDep = Annotated[Clock, Depends(get_clock)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def source_of(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def authenticated(
    request: Request, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> AuthContext:
    auth = identity.load_session(
        db,
        session_secret=settings.session_secret.get_secret_value(),
        raw=request.cookies.get(sec.SESSION_COOKIE),
        request_id=request_id_of(request),
        now=clock,
    )
    if request.method in MUTATING:
        supplied = request.headers.get("x-csrf-token", "")
        if not sec.tokens_equal(supplied, auth.csrf_token):
            raise forbidden("csrf_invalid")
    return auth


def origin_checked(request: Request, settings: SettingsDep) -> None:
    allowed = {settings.app_origin, *settings.cors_origins}
    if request.headers.get("origin", "") not in allowed:
        raise forbidden("csrf_invalid")


Authed = Annotated[AuthContext, Depends(authenticated)]
OriginChecked = Depends(origin_checked)
