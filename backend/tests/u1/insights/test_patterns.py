"""Shares, typical days to pay and repeats: every figure from records, none from a guess."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from app.insights.patterns import Event, InvoiceFact, customers, repeats, share, typical_days

SENT = date(2026, 1, 1)


def invoice(case_id: str, buyer: str = "Zenith", **changes) -> InvoiceFact:
    fields = {
        "total": D("100.00"), "outstanding": D("0.00"), "invoice_date": SENT, "paid_on": None,
        "checked": False, "open_or_past_exceptions": 0,
    }  # fmt: skip
    return InvoiceFact(case_id, buyer.lower(), buyer, **{**fields, **changes})


def test_share_is_a_percent_with_one_place_and_none_of_nothing() -> None:
    assert share(D("1"), D("3")) == D("33.3")
    assert share(D("1"), D("16")) == D("6.3")  # 6.25 rounds half up
    assert share(D("0"), D("0")) is None


@pytest.mark.parametrize(
    ("days", "expected"),
    [([], None), ([10, 20, 30, 40], None), ([90, 10, 20, 30, 40], D("30")),
     ([10, 20, 31, 40, 50, 60], D("35.5"))],
)  # fmt: skip
def test_typical_days_need_five_payments(days: list[int], expected: D | None) -> None:
    assert typical_days(days) == expected


def test_customers_are_ranked_by_what_was_invoiced_and_unknown_totals_are_counted() -> None:
    zenith, orbit, blank = customers(
        [
            invoice("a", "Orbit", total=D("300.00"), outstanding=D("100.00")),
            invoice("b", total=D("600.00"), outstanding=D("300.00")),
            invoice("c", total=D("100.00"), outstanding=D("-20.00")),  # overpaid: nothing is due
            invoice("d", total=None, outstanding=None),
            invoice("e", "Blank", total=None, outstanding=None),
        ]
    )
    assert (zenith.name, zenith.invoiced, zenith.invoiced_share) == ("Zenith", D("700.00"), D("70.0"))  # fmt: skip
    assert (zenith.outstanding, zenith.outstanding_share) == (D("300.00"), D("75.0"))
    assert (zenith.unknown_totals, [i.case_id for i in zenith.invoices]) == (1, ["b", "c", "d"])
    assert (orbit.invoiced_share, orbit.outstanding_share) == (D("30.0"), D("25.0"))
    assert (blank.name, blank.invoiced, blank.unknown_totals) == ("Blank", D("0.00"), 1)
    assert customers([]) == []


def test_days_to_pay_run_from_the_invoice_to_the_last_receipt() -> None:
    paid = [invoice(str(n), paid_on=SENT + timedelta(days=n * 10)) for n in range(1, 6)]
    [zenith] = customers(
        [
            *paid,
            invoice("advance", paid_on=SENT - timedelta(days=3)),
            invoice("undated", invoice_date=None, paid_on=SENT),
        ]
    )
    assert (zenith.paid_count, zenith.typical_days) == (5, D("30"))
    [few] = customers(paid[:4])
    assert (few.paid_count, few.typical_days) == (4, None)


def test_exceptions_are_counted_among_checked_invoices_only() -> None:
    [zenith] = customers(
        [
            invoice("a", checked=True, open_or_past_exceptions=2),
            invoice("b", checked=True),
            invoice("c"),
        ]
    )
    assert (zenith.checked, zenith.with_exceptions) == (2, 1)


def event(record: str, *, happened: bool = True, who: str | None = "Steelco") -> Event:
    return Event("supplier-late", "late", who, record, record.upper(), happened)


def test_a_repeat_needs_two_records_and_says_out_of_how_many() -> None:
    found = repeats(
        [
            event("a"), event("a"), event("b"), event("c", happened=False),
            event("d", who="Other"), event("d", who="Other"), event("e", who="Other", happened=False),
        ]
    )  # fmt: skip
    assert [(p.who, [e.record_id for e in p.happened], p.out_of) for p in found] == [
        ("Steelco", ["a", "b"], 3)
    ]


def test_repeats_come_most_frequent_first() -> None:
    found = repeats([event(r, who=None) for r in "ab"] + [event(r, who="S") for r in "abc"])
    assert [(p.who, len(p.happened)) for p in found] == [("S", 3), (None, 2)]
