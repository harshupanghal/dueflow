"""What one case is owed: the bank credits linked to it, its adjustments and its payment status.

Read-only. A credit is linked to a case by reconciliation or by a person on the Payments page
(``PaymentMatch.case_id``), or split by a person across several cases (``PaymentAllocation``); this
view never changes either. Adjustments are recorded in ``adjustments``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.payments.adjustments import active_adjustments
from app.payments.case_status import payment_status
from app.payments.invoice_values import invoice_totals_and_dates
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import (
    BankTransaction,
    Case,
    PaymentAllocation,
    PaymentMatch,
    PaymentStatement,
)


def _credits(
    session: Session, ctx: WorkspaceContext, case_id: str
) -> list[tuple[Decimal, BankTransaction, PaymentMatch, PaymentStatement]]:
    """Every credit counted for the case: linked whole, or the case's part of a split receipt."""
    share = PaymentAllocation.amount
    rows = session.execute(
        select(share, BankTransaction, PaymentMatch, PaymentStatement)
        .join(PaymentMatch, PaymentMatch.transaction_id == BankTransaction.transaction_id)
        .join(PaymentStatement, PaymentStatement.statement_id == BankTransaction.statement_id)
        .outerjoin(
            PaymentAllocation,
            (PaymentAllocation.transaction_id == BankTransaction.transaction_id)
            & (PaymentAllocation.case_id == case_id),
        )
        .where(
            PaymentMatch.workspace_id == ctx.workspace_id,
            or_(PaymentMatch.case_id == case_id, PaymentAllocation.case_id == case_id),
            BankTransaction.direction == "credit",
        )
        .order_by(BankTransaction.txn_date, PaymentStatement.uploaded_at, BankTransaction.line_ref)
    ).all()
    return [
        (part if part is not None else txn.amount, txn, match, statement)
        for part, txn, match, statement in rows
    ]


def case_payments(session: Session, ctx: WorkspaceContext, case_id: str) -> dict[str, Any]:
    scoped(session, ctx, Case, "case_id").require(case_id, what="The case")
    rows = _credits(session, ctx, case_id)
    totals, _ = invoice_totals_and_dates(session, ctx, [case_id])
    total = totals.get(case_id)
    adjustments = active_adjustments(session, ctx, case_id)
    summary = payment_status(
        total, [amount for amount, _, _, _ in rows], [a.amount for a in adjustments]
    )
    return {
        "caseId": case_id,
        "status": summary.status,
        "invoiceTotal": f"{total:.2f}" if total is not None else None,
        "received": f"{summary.received:.2f}",
        "adjusted": f"{summary.adjusted:.2f}",
        "outstanding": f"{summary.outstanding:.2f}" if summary.outstanding is not None else None,
        "payments": [
            {
                "transactionId": txn.transaction_id,
                "statementId": statement.statement_id,
                "statementName": statement.original_name,
                "date": txn.txn_date.isoformat(),
                "amount": f"{amount:.2f}",
                "splitFrom": f"{txn.amount:.2f}" if match.status == "split" else None,
                "reference": txn.reference,
                "linkedBy": "person" if match.resolved_at else "reconciliation",
            }
            for amount, txn, match, statement in rows
        ],
        "adjustments": [
            {
                "adjustmentId": a.adjustment_id,
                "kind": a.kind,
                "amount": f"{a.amount:.2f}",
                "date": a.adjusted_on.isoformat(),
                "reference": a.reference,
                "note": a.note,
            }
            for a in adjustments
        ],
    }
