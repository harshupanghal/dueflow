"""Lifecycle and deletion routes (C1)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from app.case import directory
from app.case import service as case_service
from app.identity.deps import Authed, ClockDep, DbDep
from app.lifecycle import actions, retention
from app.platform.authz import authorize
from app.platform.errors import validation_failed

router = APIRouter()

Action = Literal[
    "request-acceptance",
    "accept",
    "close",
    "reopen",
    "resolve-send-delivered",
    "resolve-send-not-sent",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ActionBody(StrictModel):
    caseVersion: int = Field(ge=0, le=1_000_000)  # noqa: N815 - contract field names
    reason: str | None = Field(default=None, max_length=500)


class DeleteBody(StrictModel):
    confirmCaseNumber: str = Field(max_length=20)  # noqa: N815
    reason: str | None = Field(default=None, max_length=500)  # accepted, never stored


@router.post("/cases/{case_id}/actions/{action}", name="case_action")
def case_action(
    case_id: str, action: Action, body: ActionBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    permission = actions.PERMISSIONS[action]
    if permission:
        authorize(db, auth.ctx, permission, case_id=case_id, now=clock)
    with db.begin() as s:
        case = actions.apply_action(s, auth.ctx, case_id, action, body.caseVersion, now=clock)
        return directory.case_view(case, auth.ctx.role)


@router.delete("/cases/{case_id}", status_code=202, name="delete_case")
def delete_case(
    case_id: str, body: DeleteBody, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "delete", case_id=case_id, now=clock)
    with db.begin() as s:
        case = case_service.get_case(s, auth.ctx, case_id)
        if body.confirmCaseNumber != case.case_number:
            raise validation_failed("confirmCaseNumber", "Type the case number to delete it.")
        view = directory.case_view(
            case_service.begin_deletion(s, auth.ctx, case_id, now=clock), auth.ctx.role
        )
    retention.purge(db, request.app.state.store, auth.ctx, case_id, "manual", now=clock)
    return view
