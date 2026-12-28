"""Read stored bank statements, and let a person decide which case a receipt belongs to.

How rows get in is in ``ingest.py``."""

from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.payments import allocations, reconcile
from app.payments.ingest import STATUSES
from app.payments.invoice_values import invoice_totals_and_dates
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import validation_failed
from app.platform.models import (
    BankTransaction,
    Case,
    PaymentMatch,
    PaymentStatement,
)


def statement_rows(session: Session, ctx: WorkspaceContext, statement_id: str) -> list[Any]:
    return list(
        session.execute(
            select(BankTransaction, PaymentMatch)
            .join(PaymentMatch, PaymentMatch.transaction_id == BankTransaction.transaction_id)
            .where(
                BankTransaction.workspace_id == ctx.workspace_id,
                BankTransaction.statement_id == statement_id,
            )
            .order_by(BankTransaction.line_ref)
        ).all()
    )


def _transaction_view(
    txn: BankTransaction, match: PaymentMatch, shares: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    return {
        "transactionId": txn.transaction_id,
        "lineRef": txn.line_ref,
        "date": txn.txn_date.isoformat(),
        "amount": f"{txn.amount:.2f}",
        "direction": txn.direction,
        "reference": txn.reference,
        "match": {
            "status": match.status,
            "caseId": match.case_id,
            "comparedValues": match.compared_values,
            "allocations": shares or [],
            "unallocated": match.compared_values.get("unallocated"),
            "resolvedBy": match.resolved_by,
            "resolvedAt": match.resolved_at.isoformat() if match.resolved_at else None,
        },
    }


def _locked_credit(
    session: Session, ctx: WorkspaceContext, transaction_id: str, field: str
) -> tuple[BankTransaction, PaymentMatch]:
    """The transaction and its locked match; a debit is refused (never set against invoices)."""
    txn = scoped(session, ctx, BankTransaction, "transaction_id").require(
        transaction_id, what="The transaction"
    )
    if txn.direction == "debit":
        raise validation_failed(field, "A debit cannot be matched to a case.")
    match = session.execute(
        select(PaymentMatch)
        .where(
            PaymentMatch.workspace_id == ctx.workspace_id,
            PaymentMatch.transaction_id == transaction_id,
        )
        .with_for_update()
    ).scalar_one()
    return txn, match


def _resolved(session: Session, ctx: WorkspaceContext, match: PaymentMatch, now: Clock) -> None:
    match.resolved_by = ctx.user_id
    match.resolved_at = now()
    session.flush()
    ref = ("payment_match", match.match_id)
    record(session, ctx, "payment-match-resolved", ref=ref, now=now)


def resolve_match(
    db: Database,
    ctx: WorkspaceContext,
    transaction_id: str,
    case_id: str | None,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    """A person assigns, reassigns or clears the case on a transaction (never a debit — debits are
    never reconciled against invoices). The amount comparison is still computed, never chosen."""
    with db.begin() as session:
        txn, match = _locked_credit(session, ctx, transaction_id, "caseId")
        allocations.clear(session, transaction_id)
        if case_id is None:
            status, compared_values = "unmatched", {"transactionAmount": f"{txn.amount:.2f}"}
        else:
            scoped(session, ctx, Case, "case_id").require(case_id, what="The case")
            totals, _ = invoice_totals_and_dates(session, ctx, [case_id])
            status, compared_values = reconcile.status_for_case(txn.amount, totals.get(case_id))
        match.case_id = case_id
        match.status = status
        match.compared_values = compared_values
        _resolved(session, ctx, match, now)
        return _transaction_view(txn, match)


def split_match(
    db: Database,
    ctx: WorkspaceContext,
    transaction_id: str,
    parts: list[tuple[str, str]],
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    """A person splits one receipt across several cases, replacing any earlier link or split."""
    with db.begin() as session:
        txn, match = _locked_credit(session, ctx, transaction_id, "allocations")
        allocations.split(session, ctx, txn, match, parts)
        _resolved(session, ctx, match, now)
        shares = allocations.shares(session, ctx, [transaction_id])
        return _transaction_view(txn, match, shares[transaction_id])


def _statement_view(statement: PaymentStatement, counts: dict[str, int]) -> dict[str, Any]:
    return {
        "statementId": statement.statement_id,
        "originalName": statement.original_name,
        "rowCount": statement.row_count,
        "uploadedAt": statement.uploaded_at.isoformat(),
        "counts": {status: counts.get(status, 0) for status in STATUSES},
    }


def list_statements(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    statements = scoped(session, ctx, PaymentStatement, "statement_id").list(
        order_by=(PaymentStatement.uploaded_at.desc(), PaymentStatement.statement_id)
    )
    views = []
    for statement in statements:
        rows = statement_rows(session, ctx, statement.statement_id)
        views.append(_statement_view(statement, Counter(m.status for _, m in rows)))
    return views


def get_statement(session: Session, ctx: WorkspaceContext, statement_id: str) -> dict[str, Any]:
    statement = scoped(session, ctx, PaymentStatement, "statement_id").require(
        statement_id, what="The statement"
    )
    rows = statement_rows(session, ctx, statement_id)
    view = _statement_view(statement, Counter(m.status for _, m in rows))
    shares = allocations.shares(session, ctx, [t.transaction_id for t, _ in rows])
    view["transactions"] = [_transaction_view(t, m, shares.get(t.transaction_id)) for t, m in rows]
    return view
