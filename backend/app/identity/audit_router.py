"""``GET /audit-log`` (C1): Owner only."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.audit import log
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.authz import authorize

router = APIRouter()


@router.get("/audit-log", name="get_audit_log")
def get_audit_log(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    actorId: str | None = Query(default=None, max_length=36),  # noqa: N803 - contract names
    caseId: str | None = Query(default=None, max_length=36),  # noqa: N803
    action: str | None = Query(default=None, max_length=40),
    cursor: str | None = Query(default=None, max_length=200),
) -> dict[str, Any]:
    authorize(db, auth.ctx, "read-audit-log", now=clock)
    with db.begin() as s:
        return log.read_page(
            s, auth.ctx, actor_id=actorId, case_id=caseId, action=action, cursor=cursor
        )
