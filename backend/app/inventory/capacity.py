"""Do the hours promised by a date fit the hours a work centre has: pure rules (no AI, no I/O).

For each promised date, the hours of all work promised by then are compared with the hours the
centre works from the day after the work list up to and including that date. Nothing is scheduled
or optimised: when the hours do not fit, no sequence of the work could make them fit. A week starts
on Monday, so 6 days means Monday to Saturday; public holidays and overtime are not known.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal


@dataclass(frozen=True)
class Work:
    order_id: str
    centre: str  # its key
    hours: Decimal
    due_on: date


@dataclass(frozen=True)
class Hours:
    per_day: Decimal
    days_per_week: int


@dataclass(frozen=True)
class Load:
    order_id: str
    hours: Decimal  # this order's own work
    due_on: date
    needed: Decimal  # all work promised by that date
    available: Decimal | None  # None when nobody stated the centre's hours
    short: Decimal | None


def working_days(after: date, until: date, days_per_week: int) -> int:
    """Working days after one date, up to and including another."""
    days = max((until - after).days, 0)
    weeks, rest = divmod(days, 7)
    tail = (until - timedelta(days=n) for n in range(rest))
    return weeks * days_per_week + sum(day.weekday() < days_per_week for day in tail)


def loads(work: Iterable[Work], as_of: date, centres: Mapping[str, Hours]) -> dict[str, list[Load]]:
    """By work centre, one line per order, the earliest promise first."""
    by_centre: dict[str, dict[str, tuple[date, Decimal]]] = {}
    for w in work:
        orders = by_centre.setdefault(w.centre, {})
        orders[w.order_id] = (w.due_on, orders.get(w.order_id, (w.due_on, Decimal(0)))[1] + w.hours)
    found: dict[str, list[Load]] = {}
    for centre, orders in by_centre.items():
        hours = centres.get(centre)
        lines = []
        for order_id, (due_on, own) in sorted(orders.items(), key=lambda o: o[1][0]):
            needed = sum((h for due, h in orders.values() if due <= due_on), Decimal(0))
            available = short = None
            if hours is not None:
                available = hours.per_day * working_days(as_of, due_on, hours.days_per_week)
                short = max(needed - available, Decimal(0))
            lines.append(Load(order_id, own, due_on, needed, available, short))
        found[centre] = lines
    return found
