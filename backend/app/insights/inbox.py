"""Everything that waits for a person, from every module, each with the record it is about.

Each module already decided what needs attention; this only puts the answers side by side. There is
no common score, since an overdue order and an expired licence cannot be compared.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.compliance.records import held_records
from app.exceptions.service import latest_exceptions
from app.fulfilment.view import list_orders
from app.platform.context import WorkspaceContext
from app.platform.models import BankTransaction, Buyer, Case, PaymentMatch, PaymentStatement
from app.procurement.supply import placed_orders
from app.rules.money import money_text


def _orders(session: Session, ctx: WorkspaceContext, today: date) -> list[dict[str, Any]]:
    shown = ("salesOrderId", "reference", "buyerName", "dueOn", "reasons")
    items = list_orders(session, ctx, today=today)["items"]
    return [{key: i[key] for key in shown} for i in items if i["state"] == "attention"]


def _cases(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    """Cases with an open exception, a message waiting for approval or a send with no known result."""
    exceptions = latest_exceptions(session, ctx)
    rows = session.execute(
        select(Case, Buyer.name)
        .join(Buyer, Buyer.buyer_id == Case.buyer_id)
        .where(
            Case.workspace_id == ctx.workspace_id,
            Case.deletion_status == "none",
            Case.state != "closed",
            or_(
                Case.case_id.in_(exceptions),
                Case.state == "awaiting-approval",
                Case.send_marker == "unknown",
            ),
        )
        .order_by(Case.updated_at, Case.case_id)
    ).all()
    found = []
    for case, buyer_name in rows:
        issues = [e.issue for e in exceptions.get(case.case_id, []) if e.status != "resolved"]
        waiting = None
        if case.send_marker == "unknown":
            waiting = "send-result"
        elif case.state == "awaiting-approval" and case.send_marker == "none":
            waiting = "approval"
        if issues or waiting:
            found.append(
                {
                    "caseId": case.case_id,
                    "caseNumber": case.case_number,
                    "buyerName": buyer_name,
                    "invoiceNumber": case.invoice_number,
                    "issues": issues,
                    "waiting": waiting,
                }
            )
    return found


def _receipts(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    """Bank credits no invoice was found for and nobody decided about, by statement."""
    rows = session.execute(
        select(
            PaymentStatement.statement_id,
            PaymentStatement.original_name,
            func.count(),
            func.sum(BankTransaction.amount),
        )
        .join(BankTransaction, BankTransaction.statement_id == PaymentStatement.statement_id)
        .join(PaymentMatch, PaymentMatch.transaction_id == BankTransaction.transaction_id)
        .where(
            PaymentStatement.workspace_id == ctx.workspace_id,
            BankTransaction.direction == "credit",
            PaymentMatch.status.in_(("unmatched", "ambiguous")),
            PaymentMatch.resolved_by.is_(None),
        )
        .group_by(PaymentStatement.statement_id)
        .order_by(PaymentStatement.uploaded_at, PaymentStatement.statement_id)
    ).all()
    return [
        {"statementId": i, "fileName": name, "count": count, "amount": money_text(amount)}
        for i, name, count, amount in rows
    ]


def _purchases(session: Session, ctx: WorkspaceContext, today: date) -> list[dict[str, Any]]:
    late = [
        p for p in placed_orders(session, ctx, today).values() if p.delivery.timing == "overdue"
    ]
    late.sort(key=lambda p: (-(p.delivery.days_late or 0), p.order.reference))
    return [
        {
            "orderId": p.order.order_id,
            "purchaseId": p.purchase_id,
            "reference": p.order.reference,
            "vendorName": p.vendor_name,
            "daysLate": p.delivery.days_late,
        }
        for p in late
    ]


def _records(session: Session, ctx: WorkspaceContext, today: date) -> list[dict[str, Any]]:
    return [
        {
            "requiredId": h.required.required_id,
            "name": h.required.name,
            "vendorName": h.vendor_name,
            "status": h.standing.status,
            "on": h.standing.on.isoformat() if h.standing.on else None,
            "days": h.standing.days,
        }
        for h in held_records(session, ctx, today=today)
        if h.standing.status != "valid"
    ]


def inbox_view(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    return {
        "today": today.isoformat(),
        "orders": _orders(session, ctx, today),
        "cases": _cases(session, ctx),
        "receipts": _receipts(session, ctx),
        "purchases": _purchases(session, ctx, today),
        "records": _records(session, ctx, today),
    }
