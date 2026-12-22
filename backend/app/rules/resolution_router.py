"""Exception resolution routes: a person records how an exception ended, or reopens it."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.identity.deps import Authed, ClockDep, DbDep
from app.rules import exception_resolution as resolution

router = APIRouter()


class ResolutionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: str = Field(max_length=40)  # buyer-accepted | invoice-corrected | not-an-issue
    note: str | None = Field(default=None, max_length=1000)  # the service allows 500


class ExceptionStatus(BaseModel):
    exceptionId: str  # noqa: N815 - contract field name
    status: str
    resolutionOutcome: str | None = None  # noqa: N815
    resolvedBy: str | None = None  # noqa: N815
    resolvedAt: str | None = None  # noqa: N815
    resolutionNote: str | None = None  # noqa: N815


@router.put(
    "/exceptions/{exception_id}/resolution",
    response_model=ExceptionStatus,
    response_model_exclude_none=True,
    name="resolve_exception",
)
def resolve_exception(
    exception_id: str, body: ResolutionBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        return resolution.resolve(s, auth.ctx, exception_id, body.outcome, body.note, now=clock)


@router.delete(
    "/exceptions/{exception_id}/resolution",
    response_model=ExceptionStatus,
    response_model_exclude_none=True,
    name="reopen_exception",
)
def reopen_exception(exception_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return resolution.reopen(s, auth.ctx, exception_id, now=clock)
