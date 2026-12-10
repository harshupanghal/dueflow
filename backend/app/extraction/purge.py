"""Remove a case's extraction runs and extracted values."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.models import ExtractedValue, ExtractionRun


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    runs = select(ExtractionRun.run_id).where(
        ExtractionRun.workspace_id == workspace_id, ExtractionRun.case_id == case_id
    )
    session.execute(delete(ExtractedValue).where(ExtractedValue.run_id.in_(runs)))
    session.execute(
        delete(ExtractionRun).where(
            ExtractionRun.workspace_id == workspace_id, ExtractionRun.case_id == case_id
        )
    )
