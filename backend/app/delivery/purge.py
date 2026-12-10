"""Remove a case's send attempts."""

from __future__ import annotations

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.platform.models import SendAttempt


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    session.execute(
        delete(SendAttempt).where(
            SendAttempt.workspace_id == workspace_id, SendAttempt.case_id == case_id
        )
    )
