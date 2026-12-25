"""Stock exports and work lists from CSV files."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.documents.csv_table import LineFileError
from app.inventory.line_files import MAX_ROWS, read_stock, read_work


def test_a_stock_export_with_one_row_per_store() -> None:
    lines = read_stock(b"Item Code,Godown,UOM,Closing Stock\nROD,Main,KG,40.5\nrod,Yard,kg,0\n")
    assert [(x.code, x.unit, x.location, x.quantity, x.row) for x in lines] == [
        ("ROD", "kg", "Main", Decimal("40.5"), 2),
        ("rod", "kg", "Yard", Decimal(0), 3),
    ]


def test_a_work_list_may_name_an_order_and_a_centre_on_several_rows() -> None:
    lines = read_work(b"PO No,Customer,Machine,Hrs\nZ-1,Zenith,CNC,4\nZ-1,,CNC,2.5\nZ-2,,Paint,0\n")
    assert [(x.order_reference, x.buyer, x.centre, x.hours, x.row) for x in lines] == [
        ("Z-1", "Zenith", "CNC", Decimal(4), 2),
        ("Z-1", None, "CNC", Decimal("2.5"), 3),
        ("Z-2", None, "Paint", Decimal(0), 4),
    ]


@pytest.mark.parametrize(
    ("reader", "text", "why"),
    [
        (read_stock, "item,qty\nROD,-4\n", "Row 2: the quantity"),
        (read_stock, "item,qty\nROD,4\nBOLT,1\nrod,5\n", "Rows 2 and 4"),
        (read_stock, "item,store,qty\nROD,A,4\nROD,a,5\n", "Rows 2 and 3"),
        (read_stock, "item,store,qty\nROD," + "x" * 121 + ",4\n", "the location is too long"),
        (read_stock, "item\nROD\n", "item, quantity"),
        (read_work, "order,machine,hours\n,CNC,4\n", "the order number is missing"),
        (read_work, "order,machine,hours\nZ-1,,4\n", "the work centre is missing"),
        (read_work, "order,machine,hours\nZ-1,CNC,soon\n", "Row 2: the hours"),
        (read_work, "order,hours\nZ-1,4\n", "order, work centre, hours"),
        (read_stock, "item,qty\n" + "A,1\n" * (MAX_ROWS + 1), "5000 lines"),
    ],
)
def test_a_file_that_cannot_be_read_exactly_is_refused(reader, text: str, why: str) -> None:
    with pytest.raises(LineFileError, match=why):
        reader(text.encode())
