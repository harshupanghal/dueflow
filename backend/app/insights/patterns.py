"""Patterns in recorded history: shares, days to pay, repeats (pure; no AI, no I/O).

Every figure keeps the records it was made from. Nothing is scored or predicted, and with fewer
than ``MIN_HISTORY`` paid invoices there is no typical time to pay, only the count.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

MIN_HISTORY = 5
_TENTH = Decimal("0.1")
_ZERO = Decimal("0.00")


@dataclass(frozen=True)
class InvoiceFact:
    case_id: str
    buyer_id: str
    buyer_name: str
    total: Decimal | None  # confirmed by a person
    outstanding: Decimal | None  # negative when overpaid
    invoice_date: date | None
    paid_on: date | None  # the last bank credit, once nothing is due any more
    checked: bool  # the invoice checks ran
    open_or_past_exceptions: int  # of the last run, resolved ones included

    @property
    def days_to_pay(self) -> int | None:
        """``None`` too for a payment dated before its invoice: an advance says nothing here."""
        if self.invoice_date is None or self.paid_on is None or self.paid_on < self.invoice_date:
            return None
        return (self.paid_on - self.invoice_date).days


@dataclass(frozen=True)
class Customer:
    buyer_id: str
    name: str
    invoices: list[InvoiceFact]
    invoiced: Decimal
    invoiced_share: Decimal | None  # percent of all known invoice totals
    outstanding: Decimal
    outstanding_share: Decimal | None  # percent of everything still due
    unknown_totals: int  # invoices left out of the money figures
    paid_count: int  # invoices with a known time to pay
    typical_days: Decimal | None  # their median, from MIN_HISTORY on
    checked: int
    with_exceptions: int


@dataclass(frozen=True)
class Event:
    """One recorded thing that could have gone wrong, and whether it did."""

    kind: str  # exception | missing-document | supplier-late | step-late | sent-late
    subject: str  # what repeats: a category, document type, supplier or step
    who: str | None  # the buyer or supplier it repeats with, when that matters
    record_id: str
    label: str  # how people know the record
    happened: bool
    on: date | None = None  # when it was due, or the date of the invoice


@dataclass(frozen=True)
class Pattern:
    kind: str
    subject: str
    who: str | None
    happened: list[Event]
    out_of: int  # records in which it could have happened


def share(part: Decimal, whole: Decimal) -> Decimal | None:
    """Percent, half-up to 1 place; nothing to share gives no figure."""
    return (part * 100 / whole).quantize(_TENTH, rounding=ROUND_HALF_UP) if whole > 0 else None


def typical_days(days: Sequence[int]) -> Decimal | None:
    """The median, so one very late payment does not move it; ``None`` with too little history."""
    return Decimal(str(median(days))) if len(days) >= MIN_HISTORY else None


def _due(invoice: InvoiceFact) -> Decimal:
    return max(invoice.outstanding or _ZERO, _ZERO)


def customers(invoices: Sequence[InvoiceFact]) -> list[Customer]:
    """One entry per buyer, the largest amount invoiced first."""
    all_invoiced = sum((i.total for i in invoices if i.total is not None), _ZERO)
    all_due = sum(map(_due, invoices), _ZERO)
    by_buyer: dict[str, list[InvoiceFact]] = defaultdict(list)
    for invoice in invoices:
        by_buyer[invoice.buyer_id].append(invoice)
    found = []
    for buyer_id, mine in by_buyer.items():
        invoiced = sum((i.total for i in mine if i.total is not None), _ZERO)
        due = sum(map(_due, mine), _ZERO)
        days = [d for i in mine if (d := i.days_to_pay) is not None]
        checked = [i for i in mine if i.checked]
        found.append(
            Customer(
                buyer_id=buyer_id,
                name=mine[0].buyer_name,
                invoices=mine,
                invoiced=invoiced,
                invoiced_share=share(invoiced, all_invoiced),
                outstanding=due,
                outstanding_share=share(due, all_due),
                unknown_totals=sum(i.total is None for i in mine),
                paid_count=len(days),
                typical_days=typical_days(days),
                checked=len(checked),
                with_exceptions=sum(i.open_or_past_exceptions > 0 for i in checked),
            )
        )
    return sorted(found, key=lambda c: (-c.invoiced, c.name.casefold(), c.buyer_id))


def repeats(events: Iterable[Event]) -> list[Pattern]:
    """What happened in two or more records, most often first. Once is an event, not a pattern."""
    groups: dict[tuple[str, str, str | None], list[Event]] = defaultdict(list)
    for event in events:
        groups[event.kind, event.subject, event.who].append(event)
    found = []
    for (kind, subject, who), group in groups.items():
        happened = {e.record_id: e for e in group if e.happened}
        if len(happened) >= 2:
            seen = len({e.record_id for e in group})
            found.append(Pattern(kind, subject, who, list(happened.values()), seen))
    return sorted(found, key=lambda p: (-len(p.happened), p.kind, p.subject, p.who or ""))
