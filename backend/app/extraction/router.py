"""``POST /cases/{caseId}/extractions`` (C1): start extraction as a background job."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.extraction import service
from app.identity.deps import Authed, ClockDep, DbDep

router = APIRouter()


@router.post("/cases/{case_id}/extractions", status_code=202, name="start_extraction")
def start_extraction(case_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    return service.start_extraction(db, auth.ctx, case_id, now=clock)
