"""Settings routes: a person's own profile, and the workspace's name, deletion and restoring."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field

from app.audit.gate import authorize
from app.identity import closing, profile
from app.identity import security as sec
from app.identity.deps import Authed, AuthedAnywhere, ClockDep, DbDep, SettingsDep
from app.identity.router import Me
from app.identity.sessions import set_session_cookie

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileBody(StrictModel):
    name: str = Field(max_length=200)


class PasswordBody(StrictModel):
    currentPassword: str = Field(max_length=sec.PASSWORD_MAX)  # noqa: N815 - contract field name
    newPassword: str = Field(max_length=sec.PASSWORD_MAX)  # noqa: N815


class WorkspaceBody(StrictModel):
    name: str = Field(max_length=200)


class DeleteWorkspaceBody(StrictModel):
    confirmName: str = Field(max_length=200)  # noqa: N815


class RestoreBody(StrictModel):
    workspaceId: str = Field(min_length=1, max_length=36)  # noqa: N815


@router.patch("/me", response_model=Me, name="update_profile")
def update_profile(
    body: ProfileBody, auth: AuthedAnywhere, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    return profile.set_name(db, auth, body.name, now=clock)


@router.post("/me/password", status_code=204, name="change_password")
def change_password(
    body: PasswordBody, auth: AuthedAnywhere, db: DbDep, clock: ClockDep
) -> Response:
    profile.change_password(db, auth, body.currentPassword, body.newPassword, now=clock)
    return Response(status_code=204)


@router.patch("/workspace", response_model=Me, name="rename_workspace")
def rename_workspace(
    body: WorkspaceBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-workspace", now=clock)
    return closing.rename(db, auth, body.name, now=clock)


@router.delete("/workspace", response_model=Me, name="delete_workspace")
def delete_workspace(
    body: DeleteWorkspaceBody,
    response: Response,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-workspace", now=clock)
    secret = settings.session_secret.get_secret_value()
    me, raw = closing.close(db, auth, body.confirmName, session_secret=secret, now=clock)
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me


@router.post("/workspaces/restore", response_model=Me, name="restore_workspace")
def restore_workspace(
    body: RestoreBody,
    response: Response,
    auth: AuthedAnywhere,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    secret = settings.session_secret.get_secret_value()
    me, raw = closing.restore(db, auth, body.workspaceId, session_secret=secret, now=clock)
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me
