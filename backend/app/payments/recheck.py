"""Compare a stored statement again with the invoices as they are now.

A match keeps what was true when it was made. Invoices are corrected and cases are added later, so
the statement page says how many credits would come out differently, and a person applies that.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.payments.invoice_values import match_candidates
from app.payments.reconcile import MatchResult, recheck
from app.payments.service import statement_rows
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.models import PaymentMatch, PaymentStatement


def _changes(
    session: Session, ctx: WorkspaceContext, statement_id: str
) -> list[tuple[PaymentMatch, MatchResult]]:
    candidates = match_candidates(session, ctx)
    found = []
    for txn, match in statement_rows(session, ctx, statement_id):
        if txn.direction != "credit":
            continue
        now = MatchResult(match.status, match.case_id, match.compared_values)
        decided = match.resolved_by is not None
        new = recheck(txn.amount, txn.txn_date, txn.reference, now, candidates, decided=decided)
        if new != now:
            found.append((match, new))
    return found


def outdated(session: Session, ctx: WorkspaceContext, statement_id: str) -> int:
    """How many credits of a statement would be matched differently today."""
    return len(_changes(session, ctx, statement_id))


def recheck_statement(
    db: Database, ctx: WorkspaceContext, statement_id: str, *, now: Clock = utc_now
) -> int:
    with db.begin() as session:
        scoped(session, ctx, PaymentStatement, "statement_id").require(
            statement_id, what="The statement", for_update=True
        )
        changes = _changes(session, ctx, statement_id)
        for match, new in changes:
            match.status, match.case_id = new.status, new.case_id
            match.compared_values = new.compared_values
        if changes:
            ref = ("payment_statement", statement_id)
            record(session, ctx, "payment-statement-rechecked", ref=ref, now=now)
        return len(changes)
