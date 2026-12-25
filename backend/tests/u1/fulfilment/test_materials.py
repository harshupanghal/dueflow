"""Material in hand, coming or short (pure rules, 100% coverage floor)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from app.fulfilment.materials import (
    Needed,
    OrderNeeds,
    Readiness,
    StockCount,
    SupplyLine,
    share_materials,
)

D = Decimal
AS_OF = date(2026, 3, 10)


def day(n: int) -> date:
    return date(2026, 3, n)


def one(needed: str, available: str, *supplies: SupplyLine):
    placed = {str(n): {"x": s} for n, s in enumerate(supplies)}
    item = Needed("x", "kg", D(needed), D(available))
    order = OrderNeeds("a", AS_OF, [item], set(placed), day(1))
    [found] = share_materials([order], placed)["a"]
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
    order = OrderNeeds("a", AS_OF, [Needed("y", None, D(1), D(0))], {"0"}, day(1))
    assert share_materials([order], {"0": {"x": supply("9")}})["a"][0].status == "short"


# Several orders that need the same item.


def order(name: str, needed: str, due: int | None = None, **changes) -> OrderNeeds:
    item = Needed("x", "kg", D(needed), D(changes.pop("available", "0")))
    base = OrderNeeds(name, AS_OF, [item], set(), day(1), day(due) if due else None)
    return replace(base, **changes)


def shared(orders, placed=None, stock: str | None = None, unit: str | None = "kg"):
    count = StockCount(AS_OF, {("x", unit): D(stock)}) if stock is not None else None
    found = share_materials(orders, placed or {}, count)
    return {name: items[0] for name, items in found.items()}


def got(r: Readiness):
    return r.available, r.arrived, r.coming, r.short


def test_the_stock_count_goes_to_the_earliest_promise_and_is_never_counted_twice() -> None:
    orders = [order("undated", "5"), order("late", "60", 25), order("early", "50", 20)]
    found = shared(orders, stock="80")
    assert got(found["early"]) == (50, 0, 0, 0)
    assert got(found["late"]) == (30, 0, 0, 30)
    assert got(found["undated"]) == (0, 0, 0, 5)
    assert {r.counted for r in found.values()} == {80}


def test_the_older_order_goes_first_when_the_promise_is_the_same() -> None:
    orders = [order("new", "10", 20, ordered_on=day(5)), order("old", "10", 20)]
    assert got(shared(orders, stock="10")["old"]) == (10, 0, 0, 0)


def test_with_a_count_what_the_orders_own_list_says_is_available_is_not_used() -> None:
    orders = [order("a", "10", 20, available="10"), order("b", "10", 21, available="10")]
    found = shared(orders, stock="12")
    assert [got(found[n]) for n in "ab"] == [(10, 0, 0, 0), (2, 0, 0, 8)]
    assert not found["b"].shared


def test_after_a_count_every_delivery_is_stock_whoever_it_was_ordered_for() -> None:
    placed = {"po": {"x": supply("30", (10, "10"), (11, "15"))}}
    orders = [order("a", "10", 20), order("b", "10", 21, supply_ids={"po"})]
    found = shared(orders, placed, stock="0")
    assert got(found["a"]) == (0, 10, 0, 0)
    assert got(found["b"]) == (0, 5, 5, 0)  # 5 more are still owed by the order it waits for


def test_an_item_the_count_does_not_name_or_in_another_unit_falls_back_and_says_so() -> None:
    orders = [order("a", "10", 20, available="10"), order("b", "10", 21, available="4")]
    for found in (shared(orders), shared(orders, stock="99", unit="nos")):
        assert [got(found[n]) for n in "ab"] == [(10, 0, 0, 0), (4, 0, 0, 6)]
        assert [found[n].shared for n in "ab"] == [True, True]
        assert found["a"].counted is None
    alone = shared([order("a", "10", available="10")])["a"]
    assert not alone.shared
    # Two orders that both have none of it share nothing.
    assert not shared([order("a", "1"), order("b", "1")])["a"].shared


def test_one_purchase_order_is_shared_among_the_orders_linked_to_it() -> None:
    placed = {"po": {"x": supply("50", (12, "20"))}}
    linked = {"supply_ids": {"po"}}
    orders = [order("b", "40", 25, **linked), order("a", "25", 20, **linked), order("c", "5", 1)]
    found = shared(orders, placed)
    assert got(found["a"]) == (0, 20, 5, 0)
    assert got(found["b"]) == (0, 0, 25, 15)
    assert got(found["c"]) == (0, 0, 0, 5)  # not linked, so nothing of it is promised to this one


def test_an_order_waiting_for_two_suppliers_leaves_the_shared_one_to_the_other() -> None:
    placed = {"shared": {"x": supply("10")}, "own": {"x": supply("10")}}
    orders = [
        order("a", "10", 20, supply_ids={"shared", "own"}),
        order("b", "10", 21, supply_ids={"shared"}),
    ]
    assert [got(r)[2:] for r in shared(orders, placed).values()] == [(10, 0), (10, 0)]


def test_material_already_set_aside_is_served_first_and_waits_for_nothing() -> None:
    placed = {"po": {"x": supply("10")}}
    ready = order("ready", "10", 30, settled=True, supply_ids={"po"})
    open_order = order("open", "10", 20, supply_ids={"po"})
    found = shared([open_order, ready], placed, stock="12")
    assert got(found["ready"]) == (10, 0, 0, 0)
    assert got(found["open"]) == (2, 0, 8, 0)
    assert got(shared([ready], placed, stock="4")["ready"]) == (4, 0, 0, 6)


def test_material_used_before_the_count_is_no_longer_in_it() -> None:
    before = order("done", "10", 5, settled=True, used_on=AS_OF)
    after = replace(before, used_on=day(11))
    waiting = order("open", "10", 20)
    assert got(shared([before, waiting], stock="10")["open"]) == (10, 0, 0, 0)
    assert got(shared([before, waiting], stock="10")["done"]) == (10, 0, 0, 0)
    assert got(shared([after, waiting], stock="10")["open"]) == (0, 0, 0, 10)


def test_each_item_and_unit_is_shared_on_its_own() -> None:
    items = [Needed("x", "kg", D(1), D(0)), Needed("y", None, D(2), D(0))]
    count = StockCount(AS_OF, {("x", "kg"): D(1), ("y", None): D(1)})
    both = OrderNeeds("a", AS_OF, items, set(), day(1))
    found = share_materials([both, order("b", "1", 20)], {}, count)
    assert [got(r) for r in found["a"]] == [(0, 0, 0, 1), (1, 0, 0, 1)]
    assert got(found["b"][0]) == (1, 0, 0, 0)
