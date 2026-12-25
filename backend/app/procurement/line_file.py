"""Quotation or purchase-order lines from a CSV file: fixed code, no AI, no I/O.

The first row names the columns. Item, quantity and unit price are required; description, unit and
tax rate are read when present, other columns are ignored. A row that cannot be read exactly stops
the whole file and is named, so nobody compares a file with a line silently missing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.documents.csv_table import LineFileError, Record, records_of
from app.rules.money import parse_amount
from app.rules.quantity import QuantityError, parse_quantity

MAX_ROWS = 200
ITEM_COLUMNS = {
    "item": ("item", "itemcode", "itemno", "code", "sku", "partno", "partnumber", "material"),
    "description": ("description", "itemdescription", "itemname", "particulars"),
    "unit": ("unit", "uom", "units"),
}
QUANTITY_TITLES = ("quantity", "qty")
_COLUMNS = {
    **ITEM_COLUMNS,
    "quantity": QUANTITY_TITLES,
    "unitPrice": ("unitprice", "rate", "price", "unitrate"),
    "taxRate": ("taxrate", "gst", "gstrate", "tax"),
}
_REQUIRED = ("item", "quantity", "unitPrice")


def item_key(code: str) -> str:
    """Two codes are the same item when only letter case and spacing differ."""
    return " ".join(code.split()).casefold()


@dataclass(frozen=True)
class PricedLine:
    code: str
    description: str | None
    unit: str | None
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal | None  # percent; None when the file does not state it
    row: int  # as a spreadsheet numbers it: the titles are row 1
    raw_row: str

    @property
    def key(self) -> str:
        return item_key(self.code)


def item_fields(record: Record) -> tuple[str, str | None, str | None]:
    """The item code, description and unit of a row; only the code is required."""
    code = record.fields.get("item", "")
    if not 1 <= len(code) <= 60:
        raise LineFileError(f"Row {record.row}: the item code is missing or too long.")
    description = record.fields.get("description", "")[:200] or None
    return code, description, record.fields.get("unit", "")[:20].casefold() or None


def quantity_field(record: Record, name: str, *, allow_zero: bool = False) -> Decimal:
    try:
        quantity = parse_quantity(record.fields.get(name, "")).value
    except QuantityError:
        quantity = Decimal(-1)
    if quantity < 0 or (quantity == 0 and not allow_zero):
        limit = "" if allow_zero else " above zero"
        raise LineFileError(f"Row {record.row}: the {name} must be plain digits{limit}.")
    return quantity


def refuse_repeats(lines: Sequence[tuple[str, int]]) -> None:
    """Refuse a file that names one item (by key) on two rows."""
    seen: dict[str, int] = {}
    for key, row in lines:
        if key in seen:
            raise LineFileError(f"Rows {seen[key]} and {row} have the same item code.")
        seen[key] = row


def _line(record: Record) -> PricedLine:
    code, description, unit = item_fields(record)
    quantity = quantity_field(record, "quantity")
    price = parse_amount(record.fields.get("unitPrice", ""), places=4)
    if price is None:
        raise LineFileError(f"Row {record.row}: the unit price must be plain digits, like 1180.50.")
    tax_text = record.fields.get("taxRate", "").removesuffix("%").strip()
    tax = parse_amount(tax_text, allow_zero=True) if tax_text else None
    if tax_text and (tax is None or tax > 100):
        raise LineFileError(f"Row {record.row}: the tax rate must be a percentage, like 18.")
    return PricedLine(
        code, description, unit, quantity, price, tax, row=record.row, raw_row=record.raw
    )


def read_lines(data: bytes) -> list[PricedLine]:
    lines = [_line(record) for record in records_of(data, MAX_ROWS, _COLUMNS, _REQUIRED)]
    refuse_repeats([(line.key, line.row) for line in lines])
    return lines
