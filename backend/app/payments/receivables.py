"""Receivables: what each case is owed and how long it has been owed, for the whole workspace.

Read-only: ``balances`` reads the cases, then the pure rules in ``receivables_rules``. The summary
always covers every case; ``status`` only narrows the listed items.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.payments.balances import case_balances
from app.payments.receivables_rules import (
    STATUSES,
    Row,
    age_bucket,
    age_days,
    summarize,
)
from app.platform.context import WorkspaceContext
from app.platform.errors import validation_failed
from app.rules.money import money_text


def receivables(
    session: Session, ctx: WorkspaceContext, *, today: date, status: str | None = None
) -> dict[str, Any]:
    if status is not None and status not in STATUSES:
        raise validation_failed("status", "Choose one of the payment statuses.")
    rows: list[Row] = []
    items: list[dict[str, Any]] = []
    for balance in case_balances(session, ctx):
        case, payment = balance.case, balance.payment
        days = age_days(balance.invoice_date, today)
        owed = payment.outstanding is not None and payment.outstanding > 0
        rows.append(
            Row(
                payment.status,
                balance.invoice_total,
                payment.received,
                payment.adjusted,
                payment.outstanding,
                days,
            )
        )
        items.append(
            {
                "caseId": case.case_id,
                "caseNumber": case.case_number,
                "buyerName": balance.buyer_name,
                "invoiceNumber": case.invoice_number,
                "invoiceDate": balance.invoice_date.isoformat() if balance.invoice_date else None,
                "invoiceTotal": money_text(balance.invoice_total),
                "received": money_text(payment.received),
                "adjusted": money_text(payment.adjusted),
                "outstanding": money_text(payment.outstanding),
                "status": payment.status,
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
            "invoiced": money_text(total.invoiced),
            "received": money_text(total.received),
            "adjusted": money_text(total.adjusted),
            "outstanding": money_text(total.outstanding),
            "overpaid": money_text(total.overpaid),
            "unagedOutstanding": money_text(total.unaged_outstanding),
            "outstandingByAge": {k: money_text(v) for k, v in total.outstanding_by_age.items()},
            "counts": total.counts,
        },
        "items": shown,
    }
