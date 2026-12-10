"""Remove a case's confirmed values and their history."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.match_models import LineMatch
from app.platform.models import ConfirmedValue, ValueChange


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    values = select(ConfirmedValue.confirmed_value_id).where(
        ConfirmedValue.workspace_id == workspace_id, ConfirmedValue.case_id == case_id
    )
    session.execute(delete(ValueChange).where(ValueChange.confirmed_value_id.in_(values)))
    session.execute(
        delete(ConfirmedValue).where(
            ConfirmedValue.workspace_id == workspace_id, ConfirmedValue.case_id == case_id
        )
    )
    session.execute(
        delete(LineMatch).where(
            LineMatch.workspace_id == workspace_id, LineMatch.case_id == case_id
        )
    )
