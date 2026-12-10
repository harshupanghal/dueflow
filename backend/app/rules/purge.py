"""Remove a case's check runs and results."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.models import CheckResult, CheckRun


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    runs = select(CheckRun.check_run_id).where(
        CheckRun.workspace_id == workspace_id, CheckRun.case_id == case_id
    )
    session.execute(delete(CheckResult).where(CheckResult.check_run_id.in_(runs)))
    session.execute(
        delete(CheckRun).where(CheckRun.workspace_id == workspace_id, CheckRun.case_id == case_id)
    )
