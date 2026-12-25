"""How one supplier's price for an item moved (pure rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.procurement.price_history import DatedQuote, price_history
from tests.u1.procurement.test_compare import line

D = Decimal


def quoted(day: int, *lines, qid: str = "") -> DatedQuote:
    return DatedQuote(qid or f"q{day}", date(2026, 1, day), lines)


def test_each_quote_is_compared_with_the_one_before_whatever_order_they_were_added() -> None:
    [item] = price_history([quoted(20, line("x", "66")), quoted(5, line("X", "60"))])
    assert item.code == "x"  # as written on the newest quotation
    new, old = item.points  # newest first
    assert (old.change, old.change_percent) == (None, None)
    assert (new.quotation_id, new.change, new.change_percent) == ("q20", D("6"), D("10.0"))


def test_a_price_drop_is_negative_and_percent_is_half_up_to_one_place() -> None:
    [item] = price_history([quoted(1, line("X", "8")), quoted(2, line("X", "7.99"))])
    assert (item.points[0].change, item.points[0].change_percent) == (D("-0.01"), D("-0.1"))
    [item] = price_history([quoted(1, line("X", "2000")), quoted(2, line("X", "2001"))])
    assert item.points[0].change_percent == D("0.1")  # 0.05 exactly


def test_a_different_unit_is_not_compared_but_the_next_same_unit_is() -> None:
    [item] = price_history(
        [
            quoted(1, line("X", "5")),
            quoted(2, line("X", "500", unit="box")),
            quoted(3, line("X", "6")),
        ]
    )
    assert [p.change for p in item.points] == [D("1"), None, None]


def test_items_are_listed_by_code() -> None:
    items = price_history([quoted(1, line("b", "1"), line("A", "1"))])
    assert [i.code for i in items] == ["A", "b"]
    assert price_history([]) == []
