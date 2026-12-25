"""Receivables: what each case is owed and how long it has been owed, for the whole workspace.

Read-only. Five queries whatever the number of cases (cases with buyers, their confirmed invoice
totals and dates, the bank credits linked to each, its parts of split receipts, and its
adjustments), then the pure rules in ``case_status`` and ``receivables_rules``. The summary always
covers every case; ``status`` only narrows the listed items. A case being deleted is left out.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.payments.case_status import payment_status
from app.payments.receivables_rules import (
    STATUSES,
    Row,
    age_bucket,
    age_days,
    summarize,
)
from app.payments.service import invoice_totals_and_dates
from app.platform.context import WorkspaceContext
from app.platform.errors import validation_failed
from app.platform.models import (
    BankTransaction,
    Buyer,
    Case,
    CaseAdjustment,
    PaymentAllocation,
    PaymentMatch,
)


def _money(value: Decimal | None) -> str | None:
    return None if value is None else f"{value:.2f}"


def _received_by_case(session: Session, ctx: WorkspaceContext) -> dict[str, Decimal]:
    rows = session.execute(
        select(PaymentMatch.case_id, func.sum(BankTransaction.amount))
        .join(BankTransaction, BankTransaction.transaction_id == PaymentMatch.transaction_id)
        .where(
            PaymentMatch.workspace_id == ctx.workspace_id,
            PaymentMatch.case_id.is_not(None),
            BankTransaction.direction == "credit",
        )
        .group_by(PaymentMatch.case_id)
    ).all()
    received = {case_id: total for case_id, total in rows if case_id is not None}
    shares = session.execute(
        select(PaymentAllocation.case_id, func.sum(PaymentAllocation.amount))
        .where(PaymentAllocation.workspace_id == ctx.workspace_id)
        .group_by(PaymentAllocation.case_id)
    ).all()
    for case_id, total in shares:
        received[case_id] = received.get(case_id, Decimal("0")) + total
    return received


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


def receivables(
    session: Session, ctx: WorkspaceContext, *, today: date, status: str | None = None
) -> dict[str, Any]:
    if status is not None and status not in STATUSES:
        raise validation_failed("status", "Choose one of the payment statuses.")
    cases = session.execute(
        select(Case, Buyer.name)
        .join(Buyer, (Buyer.buyer_id == Case.buyer_id) & (Buyer.workspace_id == Case.workspace_id))
        .where(Case.workspace_id == ctx.workspace_id, Case.deletion_status == "none")
    ).all()
    totals, dates = invoice_totals_and_dates(session, ctx, [c.case_id for c, _ in cases])
    received = _received_by_case(session, ctx)
    adjusted = _adjusted_by_case(session, ctx)
    rows: list[Row] = []
    items: list[dict[str, Any]] = []
    for case, buyer_name in cases:
        got = received.get(case.case_id)
        less = adjusted.get(case.case_id)
        summary = payment_status(
            totals.get(case.case_id), [got] if got else [], [less] if less else []
        )
        days = age_days(dates.get(case.case_id), today)
        owed = summary.outstanding is not None and summary.outstanding > 0
        rows.append(
            Row(
                summary.status,
                totals.get(case.case_id),
                summary.received,
                summary.adjusted,
                summary.outstanding,
                days,
            )
        )
        items.append(
            {
                "caseId": case.case_id,
                "caseNumber": case.case_number,
                "buyerName": buyer_name,
                "invoiceNumber": case.invoice_number,
                "invoiceDate": d.isoformat() if (d := dates.get(case.case_id)) else None,
                "invoiceTotal": _money(totals.get(case.case_id)),
                "received": _money(summary.received),
                "adjusted": _money(summary.adjusted),
                "outstanding": _money(summary.outstanding),
                "status": summary.status,
                # Age matters only while something is still due.
                "ageDays": days if owed else None,
                "ageBucket": age_bucket(days) if owed else None,
            }
        )
    total = summarize(rows)
    shown = [i for i in items if status is None or i["status"] == status]
    # Longest-owed first; then cases with nothing aged; ties by case number.
    shown.sort(key=lambda i: (i["ageDays"] is None, -(i["ageDays"] or 0), i["caseNumber"]))
    return {
        "today": today.isoformat(),
        "summary": {
            "invoiced": _money(total.invoiced),
            "received": _money(total.received),
            "adjusted": _money(total.adjusted),
            "outstanding": _money(total.outstanding),
            "overpaid": _money(total.overpaid),
            "unagedOutstanding": _money(total.unaged_outstanding),
            "outstandingByAge": {k: _money(v) for k, v in total.outstanding_by_age.items()},
            "counts": total.counts,
        },
        "items": shown,
    }
