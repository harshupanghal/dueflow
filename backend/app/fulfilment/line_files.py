"""Customer-order lines and material lists from CSV files: fixed code, no AI, no I/O.

Read with the same strict rules as a quotation: a row that cannot be read exactly refuses the file.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.documents.csv_table import records_of
from app.procurement.line_file import (
    ITEM_COLUMNS,
    MAX_ROWS,
    QUANTITY_TITLES,
    item_fields,
    item_key,
    quantity_field,
    refuse_repeats,
)

_ORDER_COLUMNS = {**ITEM_COLUMNS, "quantity": QUANTITY_TITLES}
_MATERIAL_COLUMNS = {
    **ITEM_COLUMNS,
    "needed": ("needed", "required", "neededqty", "requiredqty", "neededquantity"),
    "available": ("available", "instock", "stock", "onhand", "availableqty", "availablequantity"),
}


@dataclass(frozen=True)
class OrderedItem:
    code: str
    description: str | None
    unit: str | None
    quantity: Decimal
    row: int
    raw_row: str


@dataclass(frozen=True)
class MaterialItem:
    code: str
    description: str | None
    unit: str | None
    needed: Decimal
    available: Decimal
    row: int


def read_order_lines(data: bytes) -> list[OrderedItem]:
    lines = [
        OrderedItem(*item_fields(r), quantity_field(r, "quantity"), r.row, r.raw)
        for r in records_of(data, MAX_ROWS, _ORDER_COLUMNS, ("item", "quantity"))
    ]
    refuse_repeats([(item_key(line.code), line.row) for line in lines])
    return lines


def read_materials(data: bytes) -> list[MaterialItem]:
    lines = [
        MaterialItem(
            *item_fields(r),
            quantity_field(r, "needed"),
            quantity_field(r, "available", allow_zero=True),
            r.row,
        )
        for r in records_of(data, MAX_ROWS, _MATERIAL_COLUMNS, ("item", "needed", "available"))
    ]
    refuse_repeats([(item_key(line.code), line.row) for line in lines])
    return lines
