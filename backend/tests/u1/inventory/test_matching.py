"""Which customer order a work-list row is about."""

from __future__ import annotations

from app.inventory.matching import KnownOrder, Match, match_order

ORDERS = [
    KnownOrder("1", "PO 7", "Zenith"),
    KnownOrder("2", "PO 7", "Orbit"),
    KnownOrder("3", "PO 8", "Orbit"),
]


def test_a_number_only_one_order_has_is_matched_whatever_the_case_and_spacing() -> None:
    assert match_order(" po  8", None, ORDERS) == Match("3")


def test_the_same_number_from_two_buyers_needs_the_buyer() -> None:
    assert match_order("PO 7", None, ORDERS) == Match(None, "several-orders")
    assert match_order("PO 7", "ORBIT", ORDERS) == Match("2")


def test_an_unknown_number_or_the_wrong_buyer_fits_nothing() -> None:
    assert match_order("PO 9", None, ORDERS) == Match(None, "no-order")
    assert match_order("PO 8", "Zenith", ORDERS) == Match(None, "no-order")
