"""Deliveries against an order: dates and quantities (pure rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.procurement.delivery import Received, delivery_of, tally

D = Decimal
ORDERED = {"x": D("10"), "y": D("4")}
DAY = date(2026, 3, 1)  # the order date; 7 days quoted, so expected on 8 March


def got(day: int, **quantities: str) -> Received:
    return Received(date(2026, 3, day), {k: D(v) for k, v in quantities.items()})


def check(receipts: list[Received], today: int = 5, days: int | None = 7):
    return delivery_of(ORDERED, DAY, days, receipts, date(2026, 3, today))


def test_nothing_received_yet() -> None:
    d = check([])
    assert (d.status, d.timing, d.expected_on) == ("waiting", "due", date(2026, 3, 8))
    assert (d.completed_on, d.days_late, d.received) == (None, None, {"x": D(0), "y": D(0)})


def test_the_expected_day_itself_is_not_overdue() -> None:
    assert (check([], today=8).timing, check([], today=8).days_late) == ("due", None)
    assert (check([], today=9).timing, check([], today=9).days_late) == ("overdue", 1)


def test_several_deliveries_complete_an_order_on_the_day_the_last_item_is_whole() -> None:
    # Listed out of order on purpose; a later extra of x does not move the completion date.
    d = check([got(12, x="1"), got(3, x="6"), got(10, x="4", y="4")], today=20)
    assert (d.status, d.timing, d.completed_on) == ("received", "late", date(2026, 3, 10))
    assert (d.days_late, d.received["x"]) == (2, D("11"))


def test_a_short_delivery_stays_open_and_becomes_overdue() -> None:
    d = check([got(3, x="10", y="3.5")], today=11)
    assert (d.status, d.timing, d.days_late, d.completed_on) == (
        "part-received",
        "overdue",
        3,
        None,
    )


@pytest.mark.parametrize(("day", "late"), [(8, 0), (6, -2)])
def test_on_or_before_the_expected_day_is_on_time(day: int, late: int) -> None:
    d = check([got(day, x="10", y="4")], today=30)
    assert (d.timing, d.days_late) == ("on-time", late)


def test_without_a_quoted_delivery_time_nothing_is_called_late() -> None:
    for receipts in ([], [got(30, x="10", y="4")]):
        d = check(receipts, today=31, days=None)
        assert (d.expected_on, d.timing, d.days_late) == (None, "no-date", None)


def test_delivery_on_the_order_day_can_be_quoted_as_zero_days() -> None:
    assert check([], today=2, days=0).days_late == 1


def test_tally_counts_each_outcome_and_never_scores() -> None:
    found = [check([]), check([], today=9), check([got(8, x="10", y="4")]), check([], days=None)]
    assert tally(found) == {"on-time": 1, "late": 0, "overdue": 1, "due": 1, "no-date": 1}
