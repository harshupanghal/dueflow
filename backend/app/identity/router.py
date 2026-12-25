"""Identity routes (C1): sign-up, verify, sign-in, sign-out, Me and the AI processing setting."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.audit.gate import authorize
from app.identity import ai_setting as ai
from app.identity import password_reset, verification
from app.identity import security as sec
from app.identity import service as identity
from app.identity.deps import (
    Authed,
    AuthedAnywhere,
    ClockDep,
    DbDep,
    OriginChecked,
    SettingsDep,
    source_of,
)
from app.identity.sessions import set_session_cookie
from app.platform.deps import get_mail
from app.platform.pipeline import request_id_of

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignupBody(StrictModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=sec.PASSWORD_MAX)
    workspaceName: str = Field(max_length=200)  # noqa: N815 - contract field name


class VerifyBody(StrictModel):
    token: str = Field(min_length=1, max_length=200)


class LoginBody(StrictModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=sec.PASSWORD_MAX)


class AiProcessingBody(StrictModel):
    enabled: bool
    consentNoticeVersion: str | None = Field(default=None, max_length=40)  # noqa: N815


class WorkspaceChoice(BaseModel):
    workspaceId: str  # noqa: N815
    name: str
    role: str
    erasedAt: datetime | None = None  # noqa: N815 - set while it is being deleted
    mayRestore: bool = False  # noqa: N815


class Invitation(BaseModel):
    """An invitation waiting for this address."""

    inviteId: str  # noqa: N815
    workspaceName: str  # noqa: N815
    role: str


class Me(BaseModel):
    userId: str  # noqa: N815
    email: str
    name: str | None = None
    signInMethods: list[str] = []  # noqa: N815
    role: str
    workspaceId: str  # noqa: N815
    workspaceName: str = ""  # noqa: N815
    workspaces: list[WorkspaceChoice] = []
    invitations: list[Invitation] = []
    erasedAt: datetime | None = None  # noqa: N815 - this workspace is being deleted
    allowedActions: list[str] = []  # noqa: N815
    aiProcessingEnabled: bool  # noqa: N815
    csrfToken: str | None = None  # noqa: N815


class AiProcessingSetting(BaseModel):
    enabled: bool
    consentNoticeVersion: str | None = None  # noqa: N815
    consentedBy: str | None = None  # noqa: N815
    consentedAt: str | None = None  # noqa: N815


@router.post("/auth/signup", status_code=202, dependencies=[OriginChecked], name="signup")
def signup(
    body: SignupBody,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    background: BackgroundTasks,
) -> Response:
    identity.signup(
        db,
        get_mail(request),
        app_origin=settings.app_origin,
        email=body.email,
        password=body.password,
        workspace_name=body.workspaceName,
        source=source_of(request),
        request_id=request_id_of(request),
        now=clock,
        later=background.add_task,
    )
    return Response(status_code=202)


class ResetRequestBody(StrictModel):
    email: str = Field(max_length=254)


class ResetConfirmBody(StrictModel):
    token: str = Field(min_length=1, max_length=200)
    newPassword: str = Field(max_length=sec.PASSWORD_MAX)  # noqa: N815 - contract field name


@router.post(
    "/auth/password-reset",
    status_code=202,
    dependencies=[OriginChecked],
    name="request_password_reset",
)
def request_password_reset(
    body: ResetRequestBody,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    background: BackgroundTasks,
) -> Response:
    password_reset.request_reset(
        db,
        get_mail(request),
        app_origin=settings.app_origin,
        email=body.email,
        source=source_of(request),
        request_id=request_id_of(request),
        now=clock,
        later=background.add_task,
    )
    return Response(status_code=202)


@router.post(
    "/auth/password-reset/confirm",
    status_code=204,
    dependencies=[OriginChecked],
    name="confirm_password_reset",
)
def confirm_password_reset(
    body: ResetConfirmBody, request: Request, db: DbDep, clock: ClockDep
) -> Response:
    password_reset.confirm_reset(
        db, body.token, body.newPassword, request_id=request_id_of(request), now=clock
    )
    return Response(status_code=204)


class ResendVerificationBody(StrictModel):
    email: str = Field(max_length=254)


@router.post(
    "/auth/verify-email/resend",
    status_code=202,
    dependencies=[OriginChecked],
    name="resend_verification",
)
def resend_verification(
    body: ResendVerificationBody,
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    background: BackgroundTasks,
) -> Response:
    verification.resend_verification(
        db,
        get_mail(request),
        app_origin=settings.app_origin,
        email=body.email,
        source=source_of(request),
        now=clock,
        later=background.add_task,
    )
    return Response(status_code=202)


@router.post(
    "/auth/verify-email", status_code=204, dependencies=[OriginChecked], name="verify_email"
)
def verify_email(body: VerifyBody, request: Request, db: DbDep, clock: ClockDep) -> Response:
    identity.verify_email(db, body.token, request_id=request_id_of(request), now=clock)
    return Response(status_code=204)


@router.post("/auth/login", dependencies=[OriginChecked], response_model=Me, name="login")
def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    me, raw = identity.login(
        db,
        session_secret=settings.session_secret.get_secret_value(),
        email=body.email,
        password=body.password,
        source=source_of(request),
        request_id=request_id_of(request),
        previous_session=request.cookies.get(sec.SESSION_COOKIE),
        now=clock,
    )
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me


@router.post("/auth/logout", status_code=204, name="logout")
def logout(auth: AuthedAnywhere, db: DbDep) -> Response:
    identity.logout(db, auth.raw_session)
    response = Response(status_code=204)
    response.delete_cookie(sec.SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=Me, name="me")
def get_me(auth: AuthedAnywhere, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    return identity.me(db, auth, now=clock)


@router.get(
    "/workspace/ai-processing", response_model=AiProcessingSetting, name="get_ai_processing"
)
def get_ai_processing(auth: Authed, db: DbDep) -> dict[str, Any]:
    return ai.get_ai_setting(db, auth.ctx)


@router.put(
    "/workspace/ai-processing", response_model=AiProcessingSetting, name="put_ai_processing"
)
def put_ai_processing(
    body: AiProcessingBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "set-ai-processing", now=clock)
    return ai.set_ai_processing(
        db,
        auth.ctx,
        enabled=body.enabled,
        consent_notice_version=body.consentNoticeVersion,
        now=clock,
    )


_ = Annotated, Depends  # keep imports used by type checkers across edits
