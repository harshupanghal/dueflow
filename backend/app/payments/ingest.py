"""Store receipts and compare them with the workspace's cases (BR-Payment1).

They come from a bank statement, or from an account a person chose rows of. All in one transaction:
insert the statement and every transaction row -> run ``reconcile`` against the workspace's cases ->
insert one ``PaymentMatch`` per transaction. A debit (money going out) is never matched:
reconciliation is against invoices the workspace raised on its buyers, which are paid by a credit
coming in.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.documents.service import clean_name
from app.payments import csv_parse, reconcile
from app.payments.csv_parse import TxnRow
from app.payments.invoice_values import match_candidates
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.errors import conflict, validation_failed
from app.platform.models import BankTransaction, PaymentMatch, PaymentStatement

STATUSES = ("matched", "amount-mismatch", "unmatched", "ambiguous", "split")


def ingest_statement(
    db: Database, ctx: WorkspaceContext, filename: str, data: bytes, *, now: Clock = utc_now
) -> dict[str, Any]:
    txns = csv_parse.read(data)
    if txns is None:
        raise validation_failed("file", "The file is not a recognised bank-statement CSV.")
    with db.begin() as session:
        return store_rows(session, ctx, filename, hashlib.sha256(data).hexdigest(), txns, now=now)


def _compare(txn: TxnRow, candidates: Sequence[reconcile.CaseCandidate]) -> reconcile.MatchResult:
    if txn.direction == "credit":
        return reconcile.reconcile(txn.amount, txn.txn_date, txn.reference, candidates)
    shown = {"transactionAmount": f"{txn.amount:.2f}", "reason": "debit"}
    return reconcile.MatchResult("unmatched", None, shown)


def store_rows(
    session: Session,
    ctx: WorkspaceContext,
    name: str,
    content_hash: str,
    txns: Sequence[TxnRow],
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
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
            original_name=clean_name(name),
            content_hash=content_hash,
            row_count=len(txns),
            uploaded_by=ctx.user_id or "",
            uploaded_at=now(),
        )
    )
    session.flush()
    candidates = match_candidates(session, ctx)
    counts: Counter[str] = Counter()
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
                external_id=txn.external_id,
            )
        )
        result = _compare(txn, candidates)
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
    ref = ("payment_statement", statement_id)
    record(session, ctx, "payment-statement-ingested", ref=ref, now=now)
    return {
        "statementId": statement_id,
        "rowCount": len(txns),
        "counts": {status: counts[status] for status in STATUSES},
    }
