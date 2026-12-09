"""``GET /jobs/{jobId}``: poll a job of the caller's workspace (C1)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.identity.deps import Authed, DbDep
from app.platform import jobs

router = APIRouter()


@router.get("/jobs/{job_id}", name="get_job")
def get_job(job_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    return jobs.get_job(db, auth.ctx, job_id)
