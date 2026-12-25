"""Purchase order against quotation (pure rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.procurement.order_check import Finding, check_order
from tests.u1.procurement.test_compare import line

D = Decimal
DAY = date(2026, 3, 1)


def test_an_identical_order_has_no_findings() -> None:
    assert check_order([line("X", "10.00")], [line("x", "10")], DAY, DAY) == []


def test_a_higher_price_says_what_it_costs_at_the_ordered_quantity() -> None:
    assert check_order([line("X", "10.5", qty="4")], [line("X", "10", qty="4")], DAY, None) == [
        Finding("price-higher", "X", D("10"), D("10.5"), D("2.00"))
    ]


def test_a_lower_price_is_reported_as_a_saving() -> None:
    [f] = check_order([line("X", "9")], [line("X", "10")], DAY, None)
    assert (f.kind, f.cost_difference) == ("price-lower", D("-10.00"))


def test_quantity_and_tax_differences_are_separate_findings() -> None:
    found = check_order([line("X", "10", qty="12", tax=None)], [line("X", "10")], DAY, None)
    assert [(f.kind, f.quoted, f.ordered) for f in found] == [
        ("quantity-differs", D("10"), D("12")),
        ("tax-differs", D("18"), None),
    ]


def test_with_different_units_the_price_is_not_compared() -> None:
    found = check_order([line("X", "99", unit="nos")], [line("X", "10")], DAY, None)
    assert found == [Finding("unit-differs", "X", "kg", "nos")]


def test_items_on_one_side_only() -> None:
    found = check_order(
        [line("X", "1"), line("Z", "1")], [line("X", "1"), line("Y", "1")], DAY, None
    )
    assert [(f.kind, f.item) for f in found] == [("not-quoted", "Z"), ("not-ordered", "Y")]


def test_ordering_after_the_quote_expired() -> None:
    [f] = check_order([line("X", "1")], [line("X", "1")], DAY, date(2026, 2, 28))
    assert (f.kind, f.quoted, f.ordered) == ("quote-expired", "2026-02-28", "2026-03-01")
