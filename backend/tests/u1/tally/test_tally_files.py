"""Reading Tally's XML: figures with units, odd characters, and what is refused."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.documents import tally
from app.documents.csv_table import LineFileError
from app.inventory import line_files
from app.inventory.line_files import read_stock
from tests.u1.tally.samples import entry, stock, voucher, vouchers


def test_a_stock_summary_gives_items_with_their_own_unit() -> None:
    lines = read_stock(
        stock(("Rod &amp; Bar", "1,250.500 Kg"), ("BOLT", "10 Nos = 1 Box"), ("NUT", "0 Nos"), ("NEW", ""))
    )  # fmt: skip
    assert [(x.code, x.quantity, x.unit) for x in lines] == [
        ("Rod & Bar", Decimal("1250.5"), "kg"),
        ("BOLT", Decimal(10), "nos"),
        ("NUT", Decimal(0), "nos"),
    ]


def test_the_list_of_items_tally_answers_with_is_a_stock_count_too() -> None:
    data = (
        "<ENVELOPE><HEADER><STATUS>1</STATUS></HEADER><BODY><DATA><COLLECTION>"
        '<STOCKITEM NAME="Rod &amp; Bar" RESERVEDNAME=""><CLOSINGBALANCE TYPE="Quantity"> 1,250.5 Kg'
        "</CLOSINGBALANCE></STOCKITEM><STOCKITEM><NAME>BOLT</NAME><CLOSINGBALANCE> 10 Nos"
        '</CLOSINGBALANCE></STOCKITEM><STOCKITEM NAME="NEW"><CLOSINGBALANCE/></STOCKITEM>'
        "</COLLECTION></DATA></BODY></ENVELOPE>"
    )
    lines = read_stock(data.encode())
    assert [(x.code, x.quantity, x.unit) for x in lines] == [
        ("Rod & Bar", Decimal("1250.5"), "kg"),
        ("BOLT", Decimal(10), "nos"),
    ]


@pytest.mark.parametrize(
    ("data", "why"),
    [
        (stock(("ROD", "-5 Kg")), "ROD: Tally shows less than zero"),
        (stock(("ROD", "(-)5 Kg")), "ROD: Tally shows less than zero"),
        (stock(("ROD", "5 Box 3 Nos")), "ROD: the closing quantity “5 Box 3 Nos”"),
        (stock(("ROD", "1.23456 Kg")), "ROD: the closing quantity"),
        (stock(("ROD", "")), "No items with a closing quantity"),
        (stock(("ROD", "5 Kg"), ("rod", "6 Kg")), "count the same item"),
        (stock(("x" * 61, "5 Kg")), "item code"),
        (b"<ENVELOPE><DSPACCNAME></ENVELOPE>", "could not be read. Export it again"),
        (b"<ENVELOPE>&bomb;</ENVELOPE>", "could not be read. Export it again"),
    ],
)
def test_what_is_not_certain_is_refused_and_named(data: bytes, why: str) -> None:
    with pytest.raises(LineFileError, match=why.replace("(", r"\(")):
        read_stock(data)


def test_a_file_with_too_many_items_is_refused(monkeypatch) -> None:
    monkeypatch.setattr(line_files, "MAX_ROWS", 1)
    with pytest.raises(LineFileError, match="more than 1 items"):
        read_stock(stock(("A", "1 Kg"), ("B", "1 Kg")))


@pytest.mark.parametrize(
    "data", [b"item,qty\nROD,4\n", b"\xff\xfe\x00", b"<html></html>", b"\x80\x81"]
)
def test_other_files_are_not_tally_files(data: bytes) -> None:
    assert not tally.is_tally(data)
    with pytest.raises(LineFileError, match="could not be read"):
        tally.sales_orders(data)


def test_a_file_that_defines_entities_is_never_read() -> None:
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><ENVELOPE>&a;</ENVELOPE>'
    assert not tally.is_tally(bomb)


def test_sales_orders_are_read_from_a_day_book() -> None:
    data = vouchers(
        voucher(entry("GEAR-1", "40 Nos"), entry("GEAR-2", "2.5 Kg", kind="")),
        voucher(entry("GEAR-1", "1 Nos"), kind="Sales"),
        voucher(entry("GEAR-1", "1 Nos"), extra="<ISOPTIONAL>Yes</ISOPTIONAL>"),
    )
    assert tally.is_tally(data)
    [order] = tally.sales_orders(data)
    assert (order.party, order.reference, order.problems) == ("Zenith", "Z-1", [])
    assert (order.ordered_on, order.due_on) == (date(2026, 1, 5), date(2026, 1, 15))
    assert [(x.item, x.quantity, x.unit) for x in order.lines] == [
        ("GEAR-1", "40", "nos"),
        ("GEAR-2", "2.5", "kg"),
    ]


def test_an_item_on_two_lines_adds_up_and_two_dates_are_no_date() -> None:
    [order] = tally.sales_orders(
        vouchers(
            voucher(entry("GEAR-1", "40 Nos", "1-Feb-26"), entry("gear-1", "10.5 Nos", "30 Days"))
        )
    )
    assert [(x.item, x.quantity) for x in order.lines] == [("GEAR-1", "50.5")]
    assert (order.due_on, order.problems) == (None, [])


@pytest.mark.parametrize(
    ("made", "why"),
    [
        (voucher(entry("GEAR-1", "4 Nos"), entry("GEAR-1", "4 Kg")), "GEAR-1 is ordered in two"),
        (voucher(entry("GEAR-1", "0 Nos")), "GEAR-1: the quantity could not be read."),
        (voucher(entry("", "4 Nos")), "A line: the quantity could not be read."),
        (voucher(entry("GEAR-1", "4 Nos"), party=""), "The party, the order number or the date"),
        (voucher(entry("GEAR-1", "4 Nos"), day="soon"), "The party, the order number or the date"),
        (voucher(), "It has no items."),
    ],
)
def test_an_order_in_doubt_says_why(made: str, why: str) -> None:
    [order] = tally.sales_orders(vouchers(made))
    assert why in order.problems[0]


def test_a_missing_reference_falls_back_to_the_voucher_number() -> None:
    [order] = tally.sales_orders(vouchers(voucher(entry("A", "1 Nos"), reference="")))
    assert order.reference == "17"


def test_control_characters_are_dropped_and_the_rest_kept() -> None:
    [order] = tally.sales_orders(
        vouchers(voucher(entry("A&#x4;&#xE9;\x01", "1 Nos"), party="Zen&#38;Co"))
    )
    assert (order.lines[0].item, order.party) == ("Aé", "Zen&Co")


def test_a_file_without_sales_orders_is_refused() -> None:
    with pytest.raises(LineFileError, match="No sales orders were found"):
        tally.sales_orders(vouchers(voucher(entry("A", "1 Nos"), kind="Purchase")))
