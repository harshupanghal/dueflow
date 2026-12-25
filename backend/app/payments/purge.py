"""Settle what payments holds about a case being deleted.

Its credit notes and deductions go with it. A bank credit belongs to the uploaded statement, not the
case, so it stays and becomes unmatched; before this, its link to the case blocked the deletion.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.platform.models import BankTransaction, CaseAdjustment, PaymentMatch


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    linked = session.execute(
        select(PaymentMatch, BankTransaction.amount)
        .join(BankTransaction, BankTransaction.transaction_id == PaymentMatch.transaction_id)
        .where(PaymentMatch.workspace_id == workspace_id, PaymentMatch.case_id == case_id)
    ).all()
    for match, amount in linked:
        match.case_id = None
        match.status = "unmatched"
        match.compared_values = {"transactionAmount": f"{amount:.2f}"}
        match.resolved_by = None
        match.resolved_at = None
    session.flush()
    session.execute(
        delete(CaseAdjustment).where(
            CaseAdjustment.workspace_id == workspace_id, CaseAdjustment.case_id == case_id
        )
    )
