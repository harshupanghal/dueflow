"""Check and exception routes (C1): run checks, read the latest run, read exceptions with statements."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from sqlalchemy import select

from app.case import service as case_service
from app.exceptions.service import exceptions_view, latest_run
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.errors import not_found
from app.platform.models import CheckResult
from app.rules.check_run import run_checks, run_view

router = APIRouter()


@router.post("/cases/{case_id}/checks", name="run_checks")
def post_checks(case_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        out = run_checks(s, auth.ctx, case_id, now=clock)
        case = case_service.get_case(s, auth.ctx, case_id)
        return run_view(out.run, out.results, case)


@router.get("/cases/{case_id}/checks", name="get_checks")
def get_checks(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        case = case_service.get_case(s, auth.ctx, case_id)
        run = latest_run(s, auth.ctx, case_id)
        if run is None:
            raise not_found("A check run")
        results = list(
            s.execute(
                select(CheckResult).where(CheckResult.check_run_id == run.check_run_id)
            ).scalars()
        )
        return run_view(run, results, case)


@router.get("/cases/{case_id}/exceptions", name="list_exceptions")
def list_exceptions(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        case = case_service.get_case(s, auth.ctx, case_id)
        return {"items": exceptions_view(s, auth.ctx, case)}
