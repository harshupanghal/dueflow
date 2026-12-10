"""Remove a case's exceptions and their statements."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.models import CaseException, ExplanationStatement


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    found = select(CaseException.exception_id).where(
        CaseException.workspace_id == workspace_id, CaseException.case_id == case_id
    )
    session.execute(
        delete(ExplanationStatement).where(ExplanationStatement.exception_id.in_(found))
    )
    session.execute(
        delete(CaseException).where(
            CaseException.workspace_id == workspace_id, CaseException.case_id == case_id
        )
    )
