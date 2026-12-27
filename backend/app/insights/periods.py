"""The periods a person can look at, and what happened month by month (pure date and money rules).

Periods are whole months up to today, and the Indian financial year (April to March). Something
without a date belongs only to "all": nobody can say when it was.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

PERIODS = ("all", "this-month", "last-month", "last-3-months", "this-year", "last-year")
MONTHS_SHOWN = 12


@dataclass(frozen=True)
class Span:
    first: date | None = None
    last: date | None = None

    def holds(self, day: date | None) -> bool:
        if self.first is None or self.last is None:
            return True
        return day is not None and self.first <= day <= self.last


def _month_start(day: date, months_back: int = 0) -> date:
    index = day.year * 12 + day.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def _year_start(day: date) -> date:
    return date(day.year if day.month >= 4 else day.year - 1, 4, 1)


def span_of(period: str, today: date) -> Span:
    """The days of a named period, both ends included."""
    before = timedelta(days=1)
    this_month, this_year = _month_start(today), _year_start(today)
    return {
        "all": Span(),
        "this-month": Span(this_month, today),
        "last-month": Span(_month_start(today, 1), this_month - before),
        "last-3-months": Span(_month_start(today, 2), today),
        "this-year": Span(this_year, today),
        "last-year": Span(date(this_year.year - 1, 4, 1), this_year - before),
    }[period]


@dataclass
class Month:
    first: date
    invoiced: Decimal = field(default=Decimal("0.00"))
    received: Decimal = field(default=Decimal("0.00"))
    invoices: int = 0
    supplier_due: int = 0
    supplier_late: int = 0
    dispatch_due: int = 0
    dispatch_late: int = 0


def by_month(
    today: date,
    *,
    invoiced: Iterable[tuple[date, Decimal]],
    received: Iterable[tuple[date, Decimal]],
    supplier: Iterable[tuple[date, bool]],
    dispatch: Iterable[tuple[date, bool]],
) -> list[Month]:
    """The last ``MONTHS_SHOWN`` months, oldest first; each thing in the month of its own date."""
    starts = [_month_start(today, back) for back in range(MONTHS_SHOWN - 1, -1, -1)]
    months = {start: Month(start) for start in starts}
    for day, amount in invoiced:
        if month := months.get(_month_start(day)):
            month.invoiced += amount
            month.invoices += 1
    for day, amount in received:
        if month := months.get(_month_start(day)):
            month.received += amount
    for day, late in supplier:
        if month := months.get(_month_start(day)):
            month.supplier_due += 1
            month.supplier_late += late
    for day, late in dispatch:
        if month := months.get(_month_start(day)):
            month.dispatch_due += 1
            month.dispatch_late += late
    return list(months.values())
