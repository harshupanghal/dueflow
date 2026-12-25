"""Bought material against the amount invoiced, only when every part of the figure is known."""

from __future__ import annotations

from decimal import Decimal as D

from app.insights.margin import OrderFigures, OrderMargin, order_margins

ROD, BOLT = ("rod", "kg"), ("bolt", None)
PRICES = {ROD: D("62.50"), BOLT: D("1.255")}


def order(order_id: str = "a", **changes) -> OrderFigures:
    fields = {
        "sent_in_full": True,
        "needed": [(ROD, D("10")), (BOLT, D("3"))],
        "invoiced": [D("1000.00")],
    }
    return OrderFigures(order_id, **{**fields, **changes})


def test_material_is_priced_line_by_line_and_all_invoices_of_the_order_count() -> None:
    [found], left_out = order_margins([order(invoiced=[D("600.00"), D("400.00")])], PRICES)
    assert found == OrderMargin("a", D("1000.00"), D("628.77"), D("371.23"), D("62.9"))
    assert not any(left_out.values())


def test_one_unknown_leaves_the_order_out_with_its_reason() -> None:
    found, left_out = order_margins(
        [
            order("part", sent_in_full=False),
            order("no-list", needed=None),
            order("empty", needed=[]),
            order("other-unit", needed=[(("rod", "nos"), D("1"))]),
            order("no-invoice", invoiced=[]),
            order("unconfirmed", invoiced=[D("1.00"), None]),
        ],
        PRICES,
    )
    assert found == []
    assert left_out == {
        "not-sent": ["part"],
        "no-material-list": ["no-list", "empty"],
        "no-price": ["other-unit"],
        "no-invoice-value": ["no-invoice", "unconfirmed"],
    }


def test_the_largest_material_share_comes_first_and_may_pass_the_invoice() -> None:
    found, _ = order_margins(
        [order("low"), order("over", invoiced=[D("500.00")]), order("free", invoiced=[D("0.00")])],
        PRICES,
    )
    assert [(m.order_id, m.left > 0, m.material_share) for m in found] == [
        ("over", False, D("125.8")),
        ("low", True, D("62.9")),
        ("free", False, None),
    ]
