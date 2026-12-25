"""Member routes (C1): users, invites and joining."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, BackgroundTasks, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.audit.gate import authorize
from app.identity import members
from app.identity import security as sec
from app.identity.deps import Authed, ClockDep, DbDep, OriginChecked, SettingsDep, source_of
from app.platform.deps import get_mail
from app.platform.pipeline import request_id_of

router = APIRouter()
Role = Literal["accounts-executive", "owner"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InviteBody(StrictModel):
    email: str = Field(max_length=254)
    role: Role


class AcceptBody(StrictModel):
    token: str = Field(min_length=1, max_length=200)
    password: str | None = Field(default=None, max_length=sec.PASSWORD_MAX)


class PreviewBody(StrictModel):
    token: str = Field(min_length=1, max_length=200)


class RoleBody(StrictModel):
    role: Role


class User(BaseModel):
    userId: str  # noqa: N815
    email: str
    role: str


class Invite(BaseModel):
    inviteId: str  # noqa: N815
    email: str
    role: str
    status: str
    expiresAt: str  # noqa: N815


class UserList(BaseModel):
    users: list[User]
    invites: list[Invite]


class InvitePreview(BaseModel):
    inviteId: str  # noqa: N815
    email: str
    workspaceName: str  # noqa: N815
    role: str
    hasAccount: bool  # noqa: N815


class Joined(BaseModel):
    email: str


@router.get("/users", response_model=UserList, name="list_users")
def list_users(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-users", now=clock)
    return members.list_members(db, auth.ctx, now=clock)


@router.post("/invites", status_code=201, response_model=Invite, name="create_invite")
def create_invite(
    body: InviteBody,
    request: Request,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    background: BackgroundTasks,
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-users", now=clock)
    return members.invite(
        db,
        get_mail(request),
        auth.ctx,
        app_origin=settings.app_origin,
        email=body.email,
        role=body.role,
        now=clock,
        later=background.add_task,
    )


@router.post(
    "/invites/preview",
    response_model=InvitePreview,
    dependencies=[OriginChecked],
    name="preview_invite",
)
def preview_invite(
    body: PreviewBody, request: Request, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    return members.preview(db, token=body.token, source=source_of(request), now=clock)


@router.post(
    "/invites/accept", response_model=Joined, dependencies=[OriginChecked], name="accept_invite"
)
def accept_invite(body: AcceptBody, request: Request, db: DbDep, clock: ClockDep) -> dict[str, str]:
    return members.accept(
        db,
        token=body.token,
        password=body.password,
        source=source_of(request),
        request_id=request_id_of(request),
        now=clock,
    )


@router.post("/invites/{inviteId}/resend", status_code=204, name="resend_invite")
def resend_invite(
    inviteId: str,  # noqa: N803 - contract name
    request: Request,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    background: BackgroundTasks,
) -> Response:
    authorize(db, auth.ctx, "manage-users", now=clock)
    members.resend(
        db,
        get_mail(request),
        auth.ctx,
        inviteId,
        app_origin=settings.app_origin,
        now=clock,
        later=background.add_task,
    )
    return Response(status_code=204)


@router.patch("/users/{userId}", status_code=200, name="change_role")
def change_role(
    userId: str,  # noqa: N803
    body: RoleBody,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
) -> Response:
    authorize(db, auth.ctx, "manage-users", now=clock)
    members.change_role(db, auth.ctx, userId, body.role, now=clock)
    return Response(status_code=200)


@router.delete("/users/{userId}", status_code=204, name="remove_user")
def remove_user(
    userId: str,  # noqa: N803
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
) -> Response:
    authorize(db, auth.ctx, "manage-users", now=clock)
    members.remove(db, auth.ctx, userId, now=clock)
    return Response(status_code=204)
