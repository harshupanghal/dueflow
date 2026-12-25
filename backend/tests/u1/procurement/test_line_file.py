"""Quotation lines from a CSV file: read exactly, or refused with the row named."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.documents.csv_table import LineFileError
from app.procurement.line_file import MAX_ROWS, read_lines


def csv(*rows: str) -> bytes:
    return "\n".join(rows).encode()


def test_reads_the_usual_column_names_and_ignores_the_rest() -> None:
    [line] = read_lines(
        csv(
            "Item Code,Description,HSN,UOM,Qty,Rate,GST %",
            " MS-10 ,MS rod,7214,KG,250.5,61.2550,18%",
        )
    )
    assert (line.code, line.description, line.unit) == ("MS-10", "MS rod", "kg")
    assert (line.quantity, line.unit_price, line.tax_rate) == (
        Decimal("250.5"),
        Decimal("61.2550"),
        Decimal("18"),
    )
    assert (line.row, line.key) == (2, "ms-10")


def test_what_is_not_stated_stays_unknown_and_zero_tax_is_a_statement() -> None:
    a, b = read_lines(csv("item,qty,price,gst", "A,1,5,", "", "B,1,5,0"))
    assert (a.tax_rate, a.unit, a.description) == (None, None, None)
    assert (b.tax_rate, b.row) == (Decimal("0"), 4)


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"\xff\xfe\x00", "not a CSV"),
        (csv("item,qty,price"), "not a CSV"),
        (csv("item,qty,price", *(f"A{i},1,1" for i in range(MAX_ROWS + 1))), "not a CSV"),
        (csv("item,qty", "A,1"), "first row"),
        (csv("item,qty,price,rate", "A,1,1,1"), "first row"),
        (csv("item,qty,price", ",1,5"), "Row 2: the item code"),
        (csv("item,qty,price", "A,1,5", "B,x,5"), "Row 3: the quantity"),
        (csv("item,qty,price", "A,0,5"), "Row 2: the quantity"),
        (csv("item,qty,price", 'A,1,"1,000"'), "Row 2: the unit price"),
        (csv("item,qty,price", "A,1,0"), "Row 2: the unit price"),
        (csv("item,qty,price,tax", "A,1,5,101"), "Row 2: the tax rate"),
        (csv("item,qty,price", "ab 1,1,5", "AB  1,2,5"), "Rows 2 and 3 have the same item code"),
        (csv("item,qty,price", ",,"), "no lines"),
    ],
)
def test_a_file_that_cannot_be_read_exactly_is_refused(data: bytes, message: str) -> None:
    with pytest.raises(LineFileError, match=message):
        read_lines(data)
