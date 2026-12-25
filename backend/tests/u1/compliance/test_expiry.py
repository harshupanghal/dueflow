"""Whether a required record is in force, and when a person should be reminded."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.compliance.expiry import Copy, Standing, standing

TODAY = date(2026, 1, 21)


def day(offset: int) -> date:
    return TODAY + timedelta(days=offset)


def copy(start: int | None, end: int | None, *, no_expiry: bool = False) -> Copy:
    return Copy(
        day(start) if start is not None else None, day(end) if end is not None else None, no_expiry
    )


@pytest.mark.parametrize(
    ("copies", "expected"),
    [
        ([], Standing("missing")),
        ([copy(None, 31)], Standing("valid", day(31), 31)),
        ([copy(None, 30)], Standing("expiring", day(30), 30)),
        ([copy(None, 0)], Standing("expiring", day(0), 0)),  # the last day still counts
        ([copy(None, -1)], Standing("expired", day(-1), -1)),
        ([copy(-400, -40), copy(-39, -5)], Standing("expired", day(-5), -5)),
        ([copy(0, None, no_expiry=True)], Standing("valid")),
        ([copy(3, 300)], Standing("not-started", day(3), 3)),
        ([copy(-9, None)], Standing("unknown")),
        ([copy(None, -5), copy(-4, None)], Standing("unknown")),
        # A renewal in hand early extends the cover only when it follows without a gap.
        ([copy(None, 10), copy(11, 375)], Standing("valid", day(375), 375)),
        ([copy(None, 10), copy(12, 375)], Standing("expiring", day(10), 10)),
        ([copy(None, 10), copy(5, None, no_expiry=True)], Standing("valid")),
        # An end nobody recorded does not hide a known end.
        ([copy(None, 10), copy(11, None)], Standing("expiring", day(10), 10)),
        ([Copy(None, date.max)], Standing("valid")),
    ],
)
def test_standing_of_a_record(copies: list[Copy], expected: Standing) -> None:
    assert standing(copies, TODAY, 30) == expected
    assert standing(list(reversed(copies)), TODAY, 30) == expected


def test_the_reminder_period_is_the_persons_own() -> None:
    copies = [copy(None, 60)]
    assert standing(copies, TODAY, 59).status == "valid"
    assert standing(copies, TODAY, 60).status == "expiring"
