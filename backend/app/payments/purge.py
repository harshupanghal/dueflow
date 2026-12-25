"""Settle what payments holds about a case being deleted.

Its credit notes and deductions go with it. A bank credit belongs to the uploaded statement, not the
case, so it stays and becomes unmatched; before this, its link to the case blocked the deletion.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.payments.allocations import split_values
from app.platform.models import (
    BankTransaction,
    CaseAdjustment,
    PaymentAllocation,
    PaymentMatch,
)


def _unlink(match: PaymentMatch, amount: Decimal) -> None:
    match.case_id = None
    match.status = "unmatched"
    match.compared_values = {"transactionAmount": f"{amount:.2f}"}
    match.resolved_by = None
    match.resolved_at = None


def _release_shares(session: Session, workspace_id: str, case_id: str) -> None:
    """The case's part of a split receipt becomes unallocated; the other cases keep theirs."""
    mine = select(PaymentAllocation.transaction_id).where(
        PaymentAllocation.workspace_id == workspace_id, PaymentAllocation.case_id == case_id
    )
    receipts = session.execute(
        select(PaymentMatch, BankTransaction.amount)
        .join(BankTransaction, BankTransaction.transaction_id == PaymentMatch.transaction_id)
        .where(PaymentMatch.transaction_id.in_(mine))
        .with_for_update(of=PaymentMatch)
    ).all()
    session.execute(
        delete(PaymentAllocation).where(
            PaymentAllocation.workspace_id == workspace_id, PaymentAllocation.case_id == case_id
        )
    )
    for match, amount in receipts:
        left = session.execute(
            select(PaymentAllocation.amount).where(
                PaymentAllocation.transaction_id == match.transaction_id
            )
        ).scalars()
        parts = list(left)
        if parts:
            match.compared_values = split_values(amount, parts)
        else:
            _unlink(match, amount)


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    linked = session.execute(
        select(PaymentMatch, BankTransaction.amount)
        .join(BankTransaction, BankTransaction.transaction_id == PaymentMatch.transaction_id)
        .where(PaymentMatch.workspace_id == workspace_id, PaymentMatch.case_id == case_id)
    ).all()
    for match, amount in linked:
        _unlink(match, amount)
    _release_shares(session, workspace_id, case_id)
    session.flush()
    session.execute(
        delete(CaseAdjustment).where(
            CaseAdjustment.workspace_id == workspace_id, CaseAdjustment.case_id == case_id
        )
    )
