"""Named periods and months: pure date rules."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.insights.periods import PERIODS, Span, by_month, span_of

FEB = date(2026, 2, 10)


@pytest.mark.parametrize(
    ("period", "first", "last"),
    [
        ("this-month", date(2026, 2, 1), FEB),
        ("last-month", date(2026, 1, 1), date(2026, 1, 31)),
        ("last-3-months", date(2025, 12, 1), FEB),
        ("this-year", date(2025, 4, 1), FEB),
        ("last-year", date(2024, 4, 1), date(2025, 3, 31)),
    ],
)
def test_the_days_of_a_period(period: str, first: date, last: date) -> None:
    span = span_of(period, FEB)
    assert (span.first, span.last) == (first, last)
    assert span.holds(first) and span.holds(last)
    assert not span.holds(date(first.year - 1, first.month, 1))
    assert not span.holds(None)


def test_the_financial_year_starts_on_the_first_of_april() -> None:
    assert span_of("this-year", date(2026, 4, 1)) == Span(date(2026, 4, 1), date(2026, 4, 1))
    assert span_of("this-year", date(2026, 3, 31)).first == date(2025, 4, 1)
    assert span_of("last-month", date(2024, 3, 31)).last == date(2024, 2, 29)


def test_all_time_holds_everything_even_without_a_date() -> None:
    assert span_of("all", FEB).holds(None) and span_of("all", FEB).holds(date(1999, 1, 1))
    assert {span_of(p, FEB).first is None for p in PERIODS} == {True, False}


def test_each_thing_counts_in_its_own_month_and_older_ones_are_not_shown() -> None:
    old = date(2025, 2, 28)
    months = by_month(
        FEB,
        invoiced=[(FEB, Decimal("10.10")), (date(2026, 2, 1), Decimal("5.05")), (old, Decimal(9))],
        received=[(date(2025, 3, 1), Decimal("7.00")), (old, Decimal(9))],
        supplier=[(FEB, True), (FEB, False), (old, True)],
        dispatch=[(date(2026, 1, 31), True), (old, True)],
    )
    assert [m.first for m in months][::11] == [date(2025, 3, 1), date(2026, 2, 1)]
    last, before, first = months[-1], months[-2], months[0]
    assert (last.invoiced, last.invoices, last.received) == (Decimal("15.15"), 2, Decimal("0.00"))
    assert (last.supplier_due, last.supplier_late) == (2, 1)
    assert (before.dispatch_due, before.dispatch_late) == (1, 1)
    assert (first.received, first.supplier_due) == (Decimal("7.00"), 0)
