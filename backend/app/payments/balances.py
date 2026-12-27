"""What each case is owed and what the bank received for it, for every case of the workspace.

Read-only. Five queries whatever the number of cases (cases with buyers, their invoice totals and
dates, the bank credits linked to each, its parts of split receipts, and its adjustments), then the
pure rule in ``case_status``. A case being deleted is left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.payments.case_status import PaymentStatus, payment_status
from app.payments.invoice_values import invoice_totals_and_dates
from app.platform.context import WorkspaceContext
from app.platform.models import (
    BankTransaction,
    Buyer,
    Case,
    CaseAdjustment,
    PaymentAllocation,
    PaymentMatch,
)


@dataclass(frozen=True)
class Balance:
    case: Case
    buyer_name: str
    invoice_total: Decimal | None  # confirmed by a person
    invoice_date: date | None
    payment: PaymentStatus
    last_received_on: date | None


@dataclass(frozen=True)
class _Received:
    amount: Decimal
    last_on: date


def _received_by_case(session: Session, ctx: WorkspaceContext) -> dict[str, _Received]:
    whole = (
        select(
            PaymentMatch.case_id, func.sum(BankTransaction.amount), func.max(BankTransaction.txn_date)
        )
        .join(BankTransaction, BankTransaction.transaction_id == PaymentMatch.transaction_id)
        .where(
            PaymentMatch.workspace_id == ctx.workspace_id,
            PaymentMatch.case_id.is_not(None),
            BankTransaction.direction == "credit",
        )
        .group_by(PaymentMatch.case_id)
    )  # fmt: skip
    shares = (
        select(
            PaymentAllocation.case_id,
            func.sum(PaymentAllocation.amount),
            func.max(BankTransaction.txn_date),
        )
        .join(BankTransaction, BankTransaction.transaction_id == PaymentAllocation.transaction_id)
        .where(PaymentAllocation.workspace_id == ctx.workspace_id)
        .group_by(PaymentAllocation.case_id)
    )
    received: dict[str, _Received] = {}
    for case_id, amount, last_on in [*session.execute(whole), *session.execute(shares)]:
        if known := received.get(case_id):
            amount, last_on = known.amount + amount, max(known.last_on, last_on)
        received[case_id] = _Received(amount, last_on)
    return received


def linked_receipts(session: Session, ctx: WorkspaceContext) -> list[tuple[date, Decimal]]:
    """Money the bank received for a case, by the day it came in; the same rows as in a balance."""
    live = (Case.workspace_id == ctx.workspace_id, Case.deletion_status == "none")
    whole = (
        select(BankTransaction.txn_date, func.sum(BankTransaction.amount))
        .join(PaymentMatch, PaymentMatch.transaction_id == BankTransaction.transaction_id)
        .join(Case, Case.case_id == PaymentMatch.case_id)
        .where(BankTransaction.direction == "credit", *live)
        .group_by(BankTransaction.txn_date)
    )
    shares = (
        select(BankTransaction.txn_date, func.sum(PaymentAllocation.amount))
        .join(PaymentAllocation, PaymentAllocation.transaction_id == BankTransaction.transaction_id)
        .join(Case, Case.case_id == PaymentAllocation.case_id)
        .where(*live)
        .group_by(BankTransaction.txn_date)
    )
    return [(day, amount) for q in (whole, shares) for day, amount in session.execute(q)]


def _adjusted_by_case(session: Session, ctx: WorkspaceContext) -> dict[str, Decimal]:
    rows = session.execute(
        select(CaseAdjustment.case_id, func.sum(CaseAdjustment.amount))
        .where(
            CaseAdjustment.workspace_id == ctx.workspace_id,
            CaseAdjustment.removed_at.is_(None),
        )
        .group_by(CaseAdjustment.case_id)
    ).all()
    return {case_id: total for case_id, total in rows}


def case_balances(session: Session, ctx: WorkspaceContext) -> list[Balance]:
    cases = session.execute(
        select(Case, Buyer.name)
        .join(Buyer, (Buyer.buyer_id == Case.buyer_id) & (Buyer.workspace_id == Case.workspace_id))
        .where(Case.workspace_id == ctx.workspace_id, Case.deletion_status == "none")
        .order_by(Case.case_number)
    ).all()
    totals, dates = invoice_totals_and_dates(session, ctx, [c.case_id for c, _ in cases])
    received = _received_by_case(session, ctx)
    adjusted = _adjusted_by_case(session, ctx)
    found = []
    for case, buyer_name in cases:
        got = received.get(case.case_id)
        less = adjusted.get(case.case_id)
        total = totals.get(case.case_id)
        found.append(
            Balance(
                case,
                buyer_name,
                total,
                dates.get(case.case_id),
                payment_status(total, [got.amount] if got else [], [less] if less else []),
                got.last_on if got else None,
            )
        )
    return found
