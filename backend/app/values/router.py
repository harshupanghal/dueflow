"""Value review routes (C1)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.identity.deps import Authed, ClockDep, DbDep
from app.rules.matching import Match
from app.values import line_matches, service

router = APIRouter()


class ConfirmValueBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(max_length=10)
    value: str | None = Field(default=None, max_length=60)
    valueVersion: int = Field(ge=0, le=1_000_000)  # noqa: N815 - contract field name


@router.get("/cases/{case_id}/values", name="list_values")
def list_values(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return service.list_values(s, auth.ctx, case_id)


@router.put("/cases/{case_id}/values/{field_key}", name="put_value")
def put_value(
    case_id: str, field_key: str, body: ConfirmValueBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        return service.put_value(
            s, auth.ctx, case_id, field_key, body.action, body.value, body.valueVersion, now=clock
        )


class LineMatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    poLineRef: str = Field(min_length=1, max_length=40)  # noqa: N815 - contract field name
    invoiceLineRef: str | None = Field(default=None, max_length=40)  # noqa: N815
    deliveryLineRef: str | None = Field(default=None, max_length=40)  # noqa: N815
    status: Literal["confirmed", "no-match"]
    matchVersion: int = Field(ge=0, le=1_000_000)  # noqa: N815


@router.get("/cases/{case_id}/line-matches", name="list_line_matches")
def list_line_matches(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return line_matches.list_matches(s, auth.ctx, case_id)


@router.put("/cases/{case_id}/line-matches", name="put_line_match")
def put_line_match(
    case_id: str, body: LineMatchBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    match = Match(body.poLineRef, body.invoiceLineRef, body.deliveryLineRef, body.status)
    with db.begin() as s:
        saved = line_matches.save_match(s, auth.ctx, case_id, match, body.matchVersion, now=clock)
        service.advance_when_ready(s, auth.ctx, case_id, clock)
        return saved
