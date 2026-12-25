"""Customer-order and material CSV files: read exactly, or refused with the row."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.documents.csv_table import LineFileError
from app.fulfilment.line_files import read_materials, read_order_lines


def test_order_lines_keep_their_row_and_source_text() -> None:
    first, second = read_order_lines(b"SKU,Qty,UOM,Notes\nGEAR-1,40,NOS,urgent\n\nGEAR-2,1.5,,\n")
    assert (first.code, first.quantity, first.unit, first.row) == ("GEAR-1", Decimal(40), "nos", 2)
    assert first.raw_row == "GEAR-1,40,NOS,urgent"
    assert (second.code, second.unit, second.description, second.row) == ("GEAR-2", None, None, 4)


def test_materials_may_have_none_available() -> None:
    [rod] = read_materials(b"Material,Description,Unit,Required,In stock\nROD,Rod 10,kg,12.5,0\n")
    assert (rod.needed, rod.available, rod.description) == (Decimal("12.5"), Decimal(0), "Rod 10")


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"item\nA\n", "each once: item, quantity"),
        (b"item,qty,quantity\nA,1,1\n", "each once"),
        (b"item,qty\n,1\n", "Row 2: the item code"),
        (b"item,qty\nA,0\n", "Row 2: the quantity must be plain digits above zero"),
        (b'item,qty\nA,"1,000"\n', "Row 2: the quantity"),
        (b"item,qty\nA,1\n a ,2\n", "Rows 2 and 3 have the same item code"),
        (b"item,qty\n , \n", "no lines"),
        (b"", "not a CSV"),
    ],
)
def test_an_order_file_that_cannot_be_read_exactly_is_refused(data: bytes, message: str) -> None:
    with pytest.raises(LineFileError, match=message):
        read_order_lines(data)


@pytest.mark.parametrize("row", [b"A,0,1", b"A,1,-1", b"A,1,", b"A,,1", b"A,x,1"])
def test_a_material_row_needs_both_quantities(row: bytes) -> None:
    with pytest.raises(LineFileError, match="Row 2"):
        read_materials(b"item,needed,available\n" + row + b"\n")
