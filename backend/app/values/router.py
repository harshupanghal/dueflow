"""Value review routes (C1)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.identity.deps import Authed, ClockDep, DbDep
from app.values import service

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
