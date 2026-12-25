"""Receivables age and totals (pure date and money rules, 100% coverage floor): written first.

Age is whole days since the invoice date, counted in India time. It is elapsed time only, never a
due date: MSMED dates and interest are out of scope (requirements.md section 4).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.payments.receivables_rules import (
    BUCKETS,
    Row,
    age_bucket,
    age_days,
    summarize,
)
from app.rules.dates import india_today


def D(text: str) -> Decimal:  # noqa: N802 - reads like a literal
    return Decimal(text)


def test_india_today_turns_over_at_midnight_india_time_not_utc() -> None:
    assert india_today(datetime(2026, 12, 22, 18, 29, tzinfo=UTC)) == date(2026, 12, 22)
    assert india_today(datetime(2026, 12, 22, 18, 30, tzinfo=UTC)) == date(2026, 12, 23)


def test_india_today_refuses_a_naive_time() -> None:
    with pytest.raises(ValueError):
        india_today(datetime(2026, 12, 22, 10, 0))


def test_age_is_whole_days_since_the_invoice_date() -> None:
    today = date(2026, 3, 1)
    assert age_days(date(2026, 3, 1), today) == 0
    assert age_days(date(2026, 2, 1), today) == 28
    assert age_days(date(2025, 3, 1), today) == 365
    assert age_days(date(2026, 3, 5), today) == -4  # an invoice dated in the future
    assert age_days(None, today) is None


@pytest.mark.parametrize(
    ("days", "bucket"),
    [
        (-4, "0-30"),
        (0, "0-30"),
        (30, "0-30"),
        (31, "31-60"),
        (60, "31-60"),
        (61, "61-90"),
        (90, "61-90"),
        (91, "90+"),
        (400, "90+"),
        (None, None),
    ],
)
def test_bucket_edges(days: int | None, bucket: str | None) -> None:
    assert age_bucket(days) == bucket


def test_bucket_names_are_in_order() -> None:
    assert BUCKETS == ("0-30", "31-60", "61-90", "90+")


def row(
    status: str, total: str | None, received: str, outstanding: str | None, days=None, adj="0.00"
) -> Row:
    return Row(
        status=status,
        invoice_total=D(total) if total else None,
        received=D(received),
        adjusted=D(adj),
        outstanding=D(outstanding) if outstanding is not None else None,
        age_days=days,
    )


def test_summary_adds_up_only_what_is_known() -> None:
    summary = summarize(
        [
            row("unpaid", "1000.00", "0.00", "1000.00", days=10),
            row("part-paid", "500.00", "200.00", "300.00", days=45),
            row("paid", "250.00", "250.00", "0.00", days=100),
            row("overpaid", "100.00", "120.00", "-20.00", days=5),
            row("total-unknown", None, "75.00", None),
        ]
    )
    assert summary.invoiced == D("1850.00")  # the unknown total is left out, not guessed
    assert summary.received == D("645.00")  # every credit counts, even on an unknown total
    assert summary.outstanding == D("1300.00")
    assert summary.overpaid == D("20.00")
    assert summary.counts == {
        "unpaid": 1,
        "part-paid": 1,
        "paid": 1,
        "settled": 0,
        "overpaid": 1,
        "total-unknown": 1,
    }
    # Only what is still due is aged; a paid or overpaid case owes nothing.
    assert summary.outstanding_by_age == {
        "0-30": D("1000.00"),
        "31-60": D("300.00"),
        "61-90": D("0.00"),
        "90+": D("0.00"),
    }


def test_outstanding_with_no_invoice_date_is_counted_but_not_aged() -> None:
    summary = summarize([row("unpaid", "400.00", "0.00", "400.00", days=None)])
    assert summary.outstanding == D("400.00")
    assert summary.unaged_outstanding == D("400.00")
    assert sum(summary.outstanding_by_age.values()) == D("0.00")


def test_an_empty_workspace_sums_to_zero() -> None:
    summary = summarize([])
    assert (summary.invoiced, summary.received, summary.outstanding, summary.overpaid) == (
        D("0.00"),
        D("0.00"),
        D("0.00"),
        D("0.00"),
    )
    assert set(summary.counts.values()) == {0}


def test_adjustments_explain_the_gap_between_invoiced_and_received() -> None:
    s = summarize(
        [
            row("settled", "1000.00", "900.00", "0.00", days=20, adj="100.00"),
            row("part-paid", "500.00", "200.00", "250.00", days=20, adj="50.00"),
            row("overpaid", "100.00", "100.00", "-10.00", days=20, adj="10.00"),
        ]
    )
    assert s.adjusted == D("160.00")
    assert s.counts["settled"] == 1
    assert s.invoiced - s.received - s.adjusted == s.outstanding - s.overpaid
