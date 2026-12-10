"""Remove a case's approvals and drafts."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.models import ApprovalRequest, Draft


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    drafts = select(Draft.draft_id).where(
        Draft.workspace_id == workspace_id, Draft.case_id == case_id
    )
    session.execute(delete(ApprovalRequest).where(ApprovalRequest.draft_id.in_(drafts)))
    session.execute(
        delete(Draft).where(Draft.workspace_id == workspace_id, Draft.case_id == case_id)
    )
