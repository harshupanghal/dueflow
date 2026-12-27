"""Deterministic bank-transaction-to-case matching: fixed code, no AI, no I/O.

Two candidate searches, tried in order: a reference match (the statement's own reference text
names a case's invoice number) and, only when that finds nothing, an amount+date fallback (the
case's confirmed invoice total exactly equals the transaction amount, invoice-dated within
``WINDOW_DAYS`` of the transaction). More than one candidate is reported, never auto-picked
(human authority); the caller decides what, if anything, to do about an ``ambiguous`` outcome.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.rules.money import round_money

WINDOW_DAYS = 45


@dataclass(frozen=True)
class CaseCandidate:
    case_id: str
    case_number: str
    invoice_number: str | None
    invoice_total: Decimal | None
    invoice_date: date | None


@dataclass(frozen=True)
class MatchResult:
    status: str  # matched | amount-mismatch | unmatched | ambiguous
    case_id: str | None
    compared_values: dict[str, str]


def _by_reference(
    reference: str | None, candidates: Sequence[CaseCandidate]
) -> list[CaseCandidate]:
    if not reference:
        return []
    text = reference.lower()
    return [c for c in candidates if c.invoice_number and c.invoice_number.lower() in text]


def _by_amount_and_date(
    amount: Decimal, txn_date: date, candidates: Sequence[CaseCandidate]
) -> list[CaseCandidate]:
    target = round_money(amount)
    return [
        c
        for c in candidates
        if c.invoice_total is not None
        and c.invoice_date is not None
        and round_money(c.invoice_total) == target
        and c.invoice_date <= txn_date <= c.invoice_date + timedelta(days=WINDOW_DAYS)
    ]


def status_for_case(amount: Decimal, invoice_total: Decimal | None) -> tuple[str, dict[str, str]]:
    """The one decision every match (automatic or human-assigned) is judged by: does the
    transaction amount equal the case's confirmed invoice total? Shared so a person resolving a
    transaction by hand gets the same deterministic answer ``reconcile`` would have given it."""
    shown = {"transactionAmount": f"{amount:.2f}"}
    if invoice_total is not None and round_money(invoice_total) == round_money(amount):
        return "matched", {**shown, "invoiceTotal": f"{invoice_total:.2f}"}
    expected = f"{invoice_total:.2f}" if invoice_total is not None else "unknown"
    return "amount-mismatch", {**shown, "invoiceTotal": expected}


def reconcile(
    amount: Decimal, txn_date: date, reference: str | None, candidates: Sequence[CaseCandidate]
) -> MatchResult:
    pool = _by_reference(reference, candidates) or _by_amount_and_date(amount, txn_date, candidates)
    shown = {"transactionAmount": f"{amount:.2f}"}
    if not pool:
        return MatchResult("unmatched", None, shown)
    if len(pool) > 1:
        ordered = sorted(pool, key=lambda c: c.case_number)
        return MatchResult(
            "ambiguous",
            None,
            {
                **shown,
                "candidateCount": str(len(pool)),
                "candidateCases": ",".join(c.case_number for c in ordered),
                "candidateCaseIds": ",".join(c.case_id for c in ordered),
            },
        )
    case = pool[0]
    status, status_shown = status_for_case(amount, case.invoice_total)
    return MatchResult(status, case.case_id, status_shown)


def recheck(
    amount: Decimal,
    txn_date: date,
    reference: str | None,
    current: MatchResult,
    candidates: Sequence[CaseCandidate],
    *,
    decided: bool,
) -> MatchResult:
    """What a credit's match would be with today's invoices. A case a person chose stays, and only
    its amount is compared again; a match they cleared or a receipt they split is never touched."""
    if not decided:
        return reconcile(amount, txn_date, reference, candidates)
    chosen = [c for c in candidates if c.case_id == current.case_id]
    if not chosen:  # cleared or split by a person, or the case is being deleted
        return current
    status, shown = status_for_case(amount, chosen[0].invoice_total)
    return MatchResult(status, current.case_id, shown)
