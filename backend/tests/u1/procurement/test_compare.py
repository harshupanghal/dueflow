"""Quotation comparison (pure money rules, 100% coverage floor)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.procurement.compare import Quote, compare
from app.procurement.line_file import PricedLine

TODAY = date(2026, 3, 1)
D = Decimal


def line(code: str, price: str, qty: str = "10", unit: str | None = "kg", tax: str | None = "18"):
    rate = D(tax) if tax is not None else None
    return PricedLine(code, None, unit, D(qty), D(price), rate, 2, "raw")


def quote(qid: str, *lines: PricedLine, freight: str | None = "0", until: date | None = None):
    return Quote(qid, lines, D(freight) if freight is not None else None, until)


def lowest(result) -> tuple[list[list[str]], list[str]]:
    cells = [[q for q, c in row.cells.items() if c.lowest] for row in result.rows]
    return cells, [q for q, t in result.totals.items() if t.lowest]


def test_like_for_like_quotes_mark_the_lowest_price_and_total() -> None:
    r = compare(
        [
            quote("a", line("X", "100"), line("Y", "20")),
            quote("b", line("x", "95"), line("Y", "30"), freight="100"),
        ],
        TODAY,
    )
    assert lowest(r) == ([["b"], ["a"]], ["a"])
    # b: 950 + 300 goods, 171 + 54 tax, 100 freight
    b = r.totals["b"]
    assert (b.goods, b.tax, b.total) == (D("1250.00"), D("225.00"), D("1575.00"))
    assert [row.issues for row in r.rows] == [(), ()]


def test_equal_prices_are_both_lowest() -> None:
    r = compare([quote("a", line("X", "5")), quote("b", line("X", "5.00"))], TODAY)
    assert lowest(r) == ([["a", "b"]], ["a", "b"])


def test_a_missing_item_stops_the_total_but_not_the_other_prices() -> None:
    r = compare([quote("a", line("X", "100"), line("Y", "20")), quote("b", line("X", "90"))], TODAY)
    assert lowest(r) == ([["b"], []], [])
    assert r.rows[1].issues == ("not-quoted-by-all",)
    assert (r.totals["a"].missing_items, r.totals["b"].missing_items) == (0, 1)


def test_different_units_or_quantities_are_never_ranked() -> None:
    r = compare(
        [
            quote("a", line("X", "100"), line("Y", "5", qty="10")),
            quote("b", line("X", "1", unit="nos"), line("Y", "4", qty="1000")),
        ],
        TODAY,
    )
    assert lowest(r) == ([[], []], [])
    assert [row.issues for row in r.rows] == [("unit-differs",), ("quantity-differs",)]


def test_a_unit_on_one_side_only_is_not_assumed_to_be_the_same() -> None:
    r = compare([quote("a", line("X", "9")), quote("b", line("X", "8", unit=None))], TODAY)
    assert r.rows[0].issues == ("unit-differs",)


def test_unstated_tax_or_freight_leaves_the_total_unknown_not_zero() -> None:
    r = compare(
        [
            quote("a", line("X", "100"), freight=None),
            quote("b", line("X", "1", tax=None)),
            quote("c", line("X", "50")),
        ],
        TODAY,
    )
    assert (r.totals["a"].total, r.totals["a"].unknowns) == (None, ("freight",))
    assert (r.totals["b"].total, r.totals["b"].tax, r.totals["b"].unknowns) == (
        None,
        None,
        ("tax",),
    )
    assert lowest(r) == ([["b"]], [])  # the unit price is still comparable, the totals are not


def test_an_expired_quote_is_shown_but_never_lowest() -> None:
    r = compare(
        [
            quote("old", line("X", "1"), until=date(2026, 2, 28)),
            quote("a", line("X", "9"), until=TODAY),  # the last day still counts
            quote("b", line("X", "8")),
        ],
        TODAY,
    )
    assert r.totals["old"].expired and not r.totals["a"].expired
    assert lowest(r) == ([["b"]], ["b"])


def test_one_quote_or_none_has_nothing_to_compare_with() -> None:
    assert lowest(compare([quote("a", line("X", "1"))], TODAY)) == ([[]], [])
    assert compare([], TODAY).rows == []


def test_line_totals_round_half_up() -> None:
    r = compare([quote("a", line("X", "0.3350", qty="3", tax="0"))], TODAY)
    assert r.rows[0].cells["a"].total == D("1.01")  # 1.005
