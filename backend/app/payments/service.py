"""Ingest a bank statement and reconcile it against the workspace's cases (BR-Payment1).

All in one transaction: validate bytes (pure) -> dedupe by content hash -> insert the statement
and every transaction row -> run ``reconcile`` against the workspace's cases -> insert one
``PaymentMatch`` per transaction. A debit (money going out) is never matched: reconciliation is
against invoices the workspace raised on its buyers, which are paid by a credit coming in.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.documents.service import clean_name
from app.payments import allocations, csv_parse, reconcile
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import conflict, validation_failed
from app.platform.models import (
    BankTransaction,
    Case,
    ConfirmedValue,
    PaymentMatch,
    PaymentStatement,
)
from app.values.readiness import CONFIRMED_STATUSES

_STATUSES = ("matched", "amount-mismatch", "unmatched", "ambiguous", "split")


def invoice_totals_and_dates(
    session: Session, ctx: WorkspaceContext, case_ids: list[str]
) -> tuple[dict[str, Decimal], dict[str, date]]:
    """Totals only once a person confirmed them; a total AI read is no amount owed yet."""
    if not case_ids:
        return {}, {}
    confirmed = session.execute(
        select(ConfirmedValue).where(
            ConfirmedValue.workspace_id == ctx.workspace_id,
            ConfirmedValue.case_id.in_(case_ids),
            ConfirmedValue.field_key.in_(("invoice.invoiceTotal", "invoice.invoiceDate")),
        )
    ).scalars()
    totals: dict[str, Decimal] = {}
    dates: dict[str, date] = {}
    for v in confirmed:
        if not v.current_value:
            continue
        if v.field_key == "invoice.invoiceTotal":
            if v.status not in CONFIRMED_STATUSES:
                continue
            try:
                totals[v.case_id] = Decimal(v.current_value)
            except InvalidOperation:
                continue
        else:
            try:
                dates[v.case_id] = date.fromisoformat(v.current_value)
            except ValueError:
                continue
    return totals, dates


def _candidates(session: Session, ctx: WorkspaceContext) -> list[reconcile.CaseCandidate]:
    cases = list(
        session.execute(select(Case).where(Case.workspace_id == ctx.workspace_id)).scalars()
    )
    if not cases:
        return []
    totals, dates = invoice_totals_and_dates(session, ctx, [c.case_id for c in cases])
    return [
        reconcile.CaseCandidate(
            case_id=c.case_id,
            case_number=c.case_number,
            invoice_number=c.invoice_number,
            invoice_total=totals.get(c.case_id),
            invoice_date=dates.get(c.case_id),
        )
        for c in cases
    ]


def ingest_statement(
    db: Database, ctx: WorkspaceContext, filename: str, data: bytes, *, now: Clock = utc_now
) -> dict[str, Any]:
    txns = csv_parse.read(data)
    if txns is None:
        raise validation_failed("file", "The file is not a recognised bank-statement CSV.")
    content_hash = hashlib.sha256(data).hexdigest()
    with db.begin() as session:
        existing = session.execute(
            select(PaymentStatement.statement_id).where(
                PaymentStatement.workspace_id == ctx.workspace_id,
                PaymentStatement.content_hash == content_hash,
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise conflict("duplicate", "This statement was already uploaded.")
        statement_id = new_id()
        session.add(
            PaymentStatement(
                statement_id=statement_id,
                workspace_id=ctx.workspace_id,
                original_name=clean_name(filename),
                content_hash=content_hash,
                row_count=len(txns),
                uploaded_by=ctx.user_id or "",
                uploaded_at=now(),
            )
        )
        session.flush()
        candidates = _candidates(session, ctx)
        counts = dict.fromkeys(_STATUSES, 0)
        for txn in txns:
            transaction_id = new_id()
            session.add(
                BankTransaction(
                    transaction_id=transaction_id,
                    workspace_id=ctx.workspace_id,
                    statement_id=statement_id,
                    line_ref=txn.line_ref,
                    txn_date=txn.txn_date,
                    amount=txn.amount,
                    direction=txn.direction,
                    reference=txn.reference,
                    raw_row=txn.raw_row,
                )
            )
            if txn.direction == "credit":
                result = reconcile.reconcile(txn.amount, txn.txn_date, txn.reference, candidates)
            else:
                result = reconcile.MatchResult(
                    "unmatched", None, {"transactionAmount": f"{txn.amount:.2f}", "reason": "debit"}
                )
            session.add(
                PaymentMatch(
                    match_id=new_id(),
                    workspace_id=ctx.workspace_id,
                    transaction_id=transaction_id,
                    case_id=result.case_id,
                    status=result.status,
                    compared_values=result.compared_values,
                    created_at=now(),
                )
            )
            counts[result.status] += 1
        record(
            session,
            ctx,
            "payment-statement-ingested",
            ref=("payment_statement", statement_id),
            now=now,
        )
    return {"statementId": statement_id, "rowCount": len(txns), "counts": counts}


def _rows_for(session: Session, ctx: WorkspaceContext, statement_id: str) -> list[Any]:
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
        "counts": {status: counts.get(status, 0) for status in _STATUSES},
    }


def list_statements(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    statements = scoped(session, ctx, PaymentStatement, "statement_id").list(
        order_by=(PaymentStatement.uploaded_at.desc(), PaymentStatement.statement_id)
    )
    views = []
    for statement in statements:
        rows = _rows_for(session, ctx, statement.statement_id)
        views.append(_statement_view(statement, Counter(m.status for _, m in rows)))
    return views


def get_statement(session: Session, ctx: WorkspaceContext, statement_id: str) -> dict[str, Any]:
    statement = scoped(session, ctx, PaymentStatement, "statement_id").require(
        statement_id, what="The statement"
    )
    rows = _rows_for(session, ctx, statement_id)
    view = _statement_view(statement, Counter(m.status for _, m in rows))
    shares = allocations.shares(session, ctx, [t.transaction_id for t, _ in rows])
    view["transactions"] = [_transaction_view(t, m, shares.get(t.transaction_id)) for t, m in rows]
    return view
