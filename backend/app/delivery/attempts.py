"""Settle a send attempt whose provider answer was never recorded."""

from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.platform.models import SendAttempt


def settle(session: Session, workspace_id: str, approval_id: str, status: str) -> None:
    session.execute(
        update(SendAttempt)
        .where(SendAttempt.workspace_id == workspace_id, SendAttempt.approval_id == approval_id)
        .values(status=status)
    )
