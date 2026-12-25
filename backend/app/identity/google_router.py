"""Google sign-in route (FR1.2, C1 ``POST /auth/google``): an ID token in, a session out.

The ID token comes from Google's sign-in script in the browser. An address with no account is not
signed up by the token alone: the answer (``reason: no_account``) lists its open invitations, and the
browser sends the token again with a ``workspaceName`` or an ``inviteId``.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.identity import security as sec
from app.identity.deps import ClockDep, DbDep, OriginChecked, SettingsDep, source_of
from app.identity.google import GoogleTokenError, GoogleVerifier
from app.identity.google_accounts import google_sign_in
from app.identity.router import Me
from app.identity.sessions import set_session_cookie
from app.platform.errors import AppError, not_found
from app.platform.pipeline import request_id_of

router = APIRouter()


class GoogleBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idToken: str = Field(min_length=1, max_length=4096)  # noqa: N815 - contract field name
    workspaceName: str | None = Field(default=None, max_length=200)  # noqa: N815
    inviteId: str | None = Field(default=None, max_length=36)  # noqa: N815


@router.post("/auth/google", dependencies=[OriginChecked], response_model=Me, name="google")
def google(
    body: GoogleBody,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    verifier: GoogleVerifier | None = getattr(request.app.state, "google", None)
    if verifier is None:
        raise not_found("Google sign-in")
    try:
        email = verifier.verify(body.idToken, clock())
    except GoogleTokenError as exc:
        raise AppError("unauthenticated", "Google sign-in could not be confirmed.") from exc
    me, raw = google_sign_in(
        db,
        email=email,
        workspace_name=body.workspaceName,
        invite_id=body.inviteId,
        session_secret=settings.session_secret.get_secret_value(),
        source=source_of(request),
        request_id=request_id_of(request),
        previous_session=request.cookies.get(sec.SESSION_COOKIE),
        now=clock,
    )
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me
