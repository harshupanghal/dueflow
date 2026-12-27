"""What a person may record as a credit note or deduction (pure rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.payments.adjustment_rules import exceeds_total
from app.rules.dates import parse_date
from app.rules.money import grouped, parse_amount

TODAY = date(2026, 3, 1)


@pytest.mark.parametrize(
    ("text", "amount"),
    [
        ("118", "118"),
        (" 118.5 ", "118.5"),
        ("0.01", "0.01"),
        ("9999999999.99", "9999999999.99"),
    ],
)
def test_plain_amounts_are_read_exactly(text: str, amount: str) -> None:
    assert parse_amount(text) == Decimal(amount)


@pytest.mark.parametrize(
    "text",
    ["", "0", "0.00", "-5", "+5", "1,180.00", "1.005", "1e3", "NaN", "Infinity", "12345678901",
     "\u0967\u0968", "5\n6", "₹5"],
)  # fmt: skip
def test_anything_else_is_refused_not_guessed_or_rounded(text: str) -> None:
    assert parse_amount(text) is None


def test_more_places_and_zero_only_where_they_make_sense() -> None:
    assert parse_amount("1.0055", places=4) == Decimal("1.0055")
    assert parse_amount("1.00555", places=4) is None
    assert parse_amount("0", allow_zero=True) == 0


def test_dates_are_iso_and_never_in_the_future() -> None:
    assert parse_date("2026-03-01", TODAY) == TODAY
    assert parse_date("2025-12-31", TODAY) == date(2025, 12, 31)
    for bad in ("2026-03-02", "2026-02-30", "01/03/2026", "20260301", ""):
        assert parse_date(bad, TODAY) is None


def test_adjustments_may_reach_the_invoice_total_but_not_pass_it() -> None:
    total = Decimal("1180.00")
    assert not exceeds_total([Decimal("1000.00")], Decimal("180.00"), total)
    assert exceeds_total([Decimal("1000.00")], Decimal("180.01"), total)
    assert not exceeds_total([], Decimal("99999.00"), None)  # unknown total: nothing to compare


def test_amounts_in_a_sentence_are_grouped_the_indian_way() -> None:
    shown = {"0": "0.00", "999.5": "999.50", "1000": "1,000.00", "1020700": "10,20,700.00",
             "123456789": "12,34,56,789.00", "-1500": "-1,500.00"}  # fmt: skip
    assert {text: grouped(Decimal(text)) for text in shown} == shown
