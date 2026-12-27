"""``POST /cases/{caseId}/extractions`` (C1): start extraction as a background job."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.extraction import service
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform import rate_limit

router = APIRouter()
# All workspaces share one AI account and one server that reads the scans.
RUNS_PER_HOUR = 60
HOUR = 60 * 60


@router.post("/cases/{case_id}/extractions", status_code=202, name="start_extraction")
def start_extraction(case_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    rate_limit.enforce(db, f"extract:workspace:{auth.ctx.workspace_id}", RUNS_PER_HOUR, HOUR, clock)
    return service.start_extraction(db, auth.ctx, case_id, now=clock)
