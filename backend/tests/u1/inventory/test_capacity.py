"""Hours promised by a date against the hours a work centre has (100% coverage floor)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.inventory.capacity import Hours, Work, loads, working_days

D = Decimal
MONDAY = date(2026, 3, 2)


def day(n: int) -> date:
    return date(2026, 3, n)


@pytest.mark.parametrize(
    ("until", "per_week", "days"),
    [
        (day(2), 6, 0),  # the day the list was counted is already in it
        (day(1), 6, 0),
        (day(3), 6, 1),
        (day(7), 6, 5),  # Saturday
        (day(8), 6, 5),  # Sunday adds nothing
        (day(8), 7, 6),
        (day(9), 5, 5),
        (day(16), 6, 12),
    ],
)
def test_working_days_after_a_monday(until: date, per_week: int, days: int) -> None:
    assert working_days(MONDAY, until, per_week) == days


def test_working_days_agree_with_counting_them_one_by_one() -> None:
    for start in range(7):
        after = MONDAY + timedelta(days=start)
        for span in range(20):
            days = [after + timedelta(days=n) for n in range(1, span + 1)]
            for per_week in (5, 6, 7):
                counted = sum(d.weekday() < per_week for d in days)
                assert working_days(after, after + timedelta(days=span), per_week) == counted


def test_an_order_is_short_only_when_all_work_promised_by_its_date_does_not_fit() -> None:
    work = [
        Work("late", "cnc", D(20), day(10)),
        Work("first", "cnc", D(16), day(4)),
        Work("last", "cnc", D(4), day(31)),
    ]
    found = loads(work, MONDAY, {"cnc": Hours(D(4), 6)})["cnc"]
    assert [(x.order_id, x.needed, x.available, x.short) for x in found] == [
        ("first", D(16), D(8), D(8)),
        ("late", D(36), D(28), D(8)),
        ("last", D(40), D(100), D(0)),
    ]


def test_orders_promised_for_the_same_day_share_that_day_and_rows_of_one_order_add_up() -> None:
    work = [
        Work("a", "cnc", D(6), day(3)),
        Work("b", "cnc", D("2.5"), day(3)),
        Work("a", "cnc", D(1), day(3)),
    ]
    a, b = loads(work, MONDAY, {"cnc": Hours(D(8), 6)})["cnc"]
    assert (a.hours, a.needed, a.short) == (D(7), D("9.5"), D("1.5"))
    assert (b.hours, b.needed, b.short) == (D("2.5"), D("9.5"), D("1.5"))


def test_a_centre_nobody_stated_hours_for_is_never_called_short() -> None:
    [found] = loads([Work("a", "paint", D(500), day(3))], MONDAY, {"cnc": Hours(D(8), 6)})["paint"]
    assert (found.needed, found.available, found.short) == (D(500), None, None)
