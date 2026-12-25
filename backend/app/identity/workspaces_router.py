"""Workspace routes for someone signed in: switch, take an invitation, create another."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response
from pydantic import BaseModel, ConfigDict, Field

from app.identity import workspaces
from app.identity.deps import AuthedAnywhere, ClockDep, DbDep, SettingsDep
from app.identity.router import Me
from app.identity.sessions import set_session_cookie

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SwitchBody(StrictModel):
    workspaceId: str = Field(min_length=1, max_length=36)  # noqa: N815 - contract field name


class JoinBody(StrictModel):
    inviteId: str = Field(min_length=1, max_length=36)  # noqa: N815


class NewWorkspaceBody(StrictModel):
    name: str = Field(max_length=200)


@router.post("/workspaces/switch", response_model=Me, name="switch_workspace")
def switch_workspace(
    body: SwitchBody,
    response: Response,
    auth: AuthedAnywhere,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    secret = settings.session_secret.get_secret_value()
    me, raw = workspaces.switch(db, auth, body.workspaceId, session_secret=secret, now=clock)
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me


@router.post("/workspaces/join", response_model=Me, name="join_workspace")
def join_workspace(
    body: JoinBody,
    response: Response,
    auth: AuthedAnywhere,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    secret = settings.session_secret.get_secret_value()
    me, raw = workspaces.join(db, auth, body.inviteId, session_secret=secret, now=clock)
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me


@router.post("/workspaces", status_code=201, response_model=Me, name="create_workspace")
def create_workspace(
    body: NewWorkspaceBody,
    response: Response,
    auth: AuthedAnywhere,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    secret = settings.session_secret.get_secret_value()
    me, raw = workspaces.create(db, auth, body.name, session_secret=secret, now=clock)
    set_session_cookie(response, raw, secure=settings.secure_cookie)
    return me
