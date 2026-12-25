"""Receivables age and totals: pure date and money rules (fixed code, no AI, no I/O).

Age is whole days since the confirmed invoice date, with "today" taken in India time (a fixed
+05:30 offset: India has no daylight saving). It is elapsed time only, never a due date: MSMED
dates and interest are out of scope (requirements.md section 4). Money is exact decimals, half-up
to 2 places (``docs/quality/rounding-rule.md``); an unknown invoice total is left out of every sum
that needs it, never guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.rules.money import round_money

INDIA = timezone(timedelta(hours=5, minutes=30))
BUCKETS = ("0-30", "31-60", "61-90", "90+")
STATUSES = ("unpaid", "part-paid", "paid", "settled", "overpaid", "total-unknown")
_ZERO = Decimal("0.00")


def india_today(now: datetime) -> date:
    if now.tzinfo is None:
        raise ValueError("a time without a zone cannot be placed in India time")
    return now.astimezone(INDIA).date()


def age_days(invoice_date: date | None, today: date) -> int | None:
    return None if invoice_date is None else (today - invoice_date).days


def age_bucket(days: int | None) -> str | None:
    if days is None:
        return None
    if days <= 30:
        return "0-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"


@dataclass(frozen=True)
class Row:
    status: str
    invoice_total: Decimal | None
    received: Decimal
    adjusted: Decimal  # credit notes, TDS and deductions
    outstanding: Decimal | None  # negative when overpaid
    age_days: int | None


@dataclass(frozen=True)
class Summary:
    invoiced: Decimal
    received: Decimal
    adjusted: Decimal
    outstanding: Decimal  # still due: unpaid and part-paid cases only
    overpaid: Decimal
    unaged_outstanding: Decimal  # still due on a case with no confirmed invoice date
    outstanding_by_age: dict[str, Decimal]
    counts: dict[str, int]


def summarize(rows: Sequence[Row]) -> Summary:
    invoiced = received = adjusted = outstanding = overpaid = unaged = _ZERO
    by_age = dict.fromkeys(BUCKETS, _ZERO)
    counts = dict.fromkeys(STATUSES, 0)
    for r in rows:
        counts[r.status] += 1
        received += r.received
        adjusted += r.adjusted
        if r.invoice_total is not None:
            invoiced += r.invoice_total
        if r.outstanding is None:
            continue
        if r.outstanding < 0:
            overpaid -= r.outstanding
        elif r.outstanding > 0:
            outstanding += r.outstanding
            bucket = age_bucket(r.age_days)
            if bucket is None:
                unaged += r.outstanding
            else:
                by_age[bucket] += r.outstanding
    return Summary(
        invoiced=round_money(invoiced),
        received=round_money(received),
        adjusted=round_money(adjusted),
        outstanding=round_money(outstanding),
        overpaid=round_money(overpaid),
        unaged_outstanding=round_money(unaged),
        outstanding_by_age={k: round_money(v) for k, v in by_age.items()},
        counts=counts,
    )
