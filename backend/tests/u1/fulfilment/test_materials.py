"""Material in hand, coming or short (pure rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.fulfilment.materials import Needed, SupplyLine, readiness

D = Decimal
AS_OF = date(2026, 3, 10)


def one(needed: str, available: str, *supplies: SupplyLine):
    item = Needed("x", "kg", D(needed), D(available))
    [found] = readiness([item], AS_OF, [{"x": s} for s in supplies])
    return found.status, found.arrived, found.coming, found.short


def supply(ordered: str, *received: tuple[int, str], unit: str | None = "kg") -> SupplyLine:
    return SupplyLine(unit, D(ordered), [(date(2026, 3, d), D(q)) for d, q in received])


def test_enough_in_stock_is_ready() -> None:
    assert one("10", "10") == ("ready", 0, 0, 0)


def test_nothing_ordered_for_a_gap_is_short_by_exactly_the_gap() -> None:
    assert one("10", "7.5") == ("short", 0, 0, D("2.5"))


def test_a_linked_order_covers_all_or_part_of_the_gap() -> None:
    assert one("10", "4", supply("6")) == ("coming", 0, 6, 0)
    assert one("10", "4", supply("2"), supply("3")) == ("short", 0, 5, 1)


def test_goods_received_after_the_list_count_and_earlier_ones_are_already_in_it() -> None:
    assert one("10", "4", supply("6", (11, "6"))) == ("ready", 6, 0, 0)
    assert one("10", "4", supply("6", (10, "6"))) == ("short", 0, 0, 6)
    assert one("10", "4", supply("6", (9, "2"), (12, "1"))) == ("short", 1, 3, 2)


def test_more_received_than_ordered_never_makes_coming_negative() -> None:
    assert one("10", "0", supply("5", (12, "8")), supply("1")) == ("short", 8, 1, 1)


def test_a_different_or_missing_unit_is_not_added_up() -> None:
    assert one("10", "4", supply("6", unit="nos")) == ("short", 0, 0, 6)
    assert one("10", "4", supply("6", unit=None)) == ("short", 0, 0, 6)


def test_an_item_the_linked_order_does_not_have() -> None:
    item = Needed("y", None, D(1), D(0))
    assert readiness([item], AS_OF, [{"x": supply("9")}])[0].status == "short"
