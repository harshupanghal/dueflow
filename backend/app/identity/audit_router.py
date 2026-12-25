"""``GET /audit-log`` (C1): Owner only."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.audit import log
from app.audit.gate import authorize
from app.identity.deps import Authed, ClockDep, DbDep

router = APIRouter()
Area = Literal[
    "cases",
    "approvals",
    "payments",
    "orders",
    "stock",
    "procurement",
    "records",
    "knowledge",
    "access",
]


class AuditSubject(BaseModel):
    """What the entry is about, and the record on whose page it is shown."""

    name: str
    kind: str
    id: str


class AuditItem(BaseModel):
    time: str
    actorId: str  # noqa: N815 - contract field names
    actorName: str | None = None  # noqa: N815
    action: str
    area: Area | None = None
    caseId: str  # noqa: N815
    subject: AuditSubject | None = None
    outcome: str


class AuditPerson(BaseModel):
    userId: str  # noqa: N815
    name: str


class AuditPage(BaseModel):
    items: list[AuditItem]
    nextCursor: str | None = None  # noqa: N815
    people: list[AuditPerson]


@router.get("/audit-log", response_model=AuditPage, name="get_audit_log")
def get_audit_log(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    actorId: str | None = Query(default=None, max_length=36),  # noqa: N803 - contract names
    caseId: str | None = Query(default=None, max_length=36),  # noqa: N803
    action: str | None = Query(default=None, max_length=40),
    area: Area | None = Query(default=None),
    cursor: str | None = Query(default=None, max_length=200),
) -> dict[str, Any]:
    authorize(db, auth.ctx, "read-audit-log", now=clock)
    with db.begin() as s:
        return log.read_page(
            s,
            auth.ctx,
            actor_id=actorId,
            case_id=caseId,
            action=action,
            area=area,
            cursor=cursor,
        )
