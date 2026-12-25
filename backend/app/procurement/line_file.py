"""Quotation or purchase-order lines from a CSV file: fixed code, no AI, no I/O.

The first row names the columns. Item, quantity and unit price are required; description, unit and
tax rate are read when present, other columns are ignored. A row that cannot be read exactly stops
the whole file and is named, so nobody compares a file with a line silently missing.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.documents.csv_table import columns_of, rows_of
from app.rules.money import parse_amount
from app.rules.quantity import QuantityError, parse_quantity

MAX_ROWS = 200
_COLUMNS = {
    "item": ("item", "itemcode", "itemno", "code", "sku", "partno", "partnumber", "material"),
    "description": ("description", "itemdescription", "itemname", "particulars"),
    "unit": ("unit", "uom", "units"),
    "quantity": ("quantity", "qty"),
    "unitPrice": ("unitprice", "rate", "price", "unitrate"),
    "taxRate": ("taxrate", "gst", "gstrate", "tax"),
}
_REQUIRED = ("item", "quantity", "unitPrice")


class LineFileError(ValueError):
    """Why the file was refused, in words for the person who uploaded it."""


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


def _line(record: dict[str, str], row: int, raw: str) -> PricedLine:
    code = record.get("item", "")
    if not 1 <= len(code) <= 60:
        raise LineFileError(f"Row {row}: the item code is missing or too long.")
    try:
        quantity = parse_quantity(record.get("quantity", "")).value
    except QuantityError:
        quantity = Decimal(0)
    if quantity <= 0:
        raise LineFileError(f"Row {row}: the quantity must be plain digits above zero.")
    price = parse_amount(record.get("unitPrice", ""), places=4)
    if price is None:
        raise LineFileError(f"Row {row}: the unit price must be plain digits, like 1180.50.")
    tax_text = record.get("taxRate", "").removesuffix("%").strip()
    tax = parse_amount(tax_text, allow_zero=True) if tax_text else None
    if tax_text and (tax is None or tax > 100):
        raise LineFileError(f"Row {row}: the tax rate must be a percentage, like 18.")
    return PricedLine(
        code=code,
        description=record.get("description", "")[:200] or None,
        unit=record.get("unit", "")[:20].casefold() or None,
        quantity=quantity,
        unit_price=price,
        tax_rate=tax,
        row=row,
        raw_row=raw,
    )


def read_lines(data: bytes) -> list[PricedLine]:
    rows = rows_of(data, MAX_ROWS)
    if rows is None:
        raise LineFileError(f"The file is not a CSV with a title row and 1 to {MAX_ROWS} lines.")
    columns = columns_of(rows[0], _COLUMNS)
    named = [c for c in columns if c]
    if any(c not in named for c in _REQUIRED) or len(named) != len(set(named)):
        raise LineFileError(
            "The first row must name the columns item, quantity and unit price, each once."
        )
    lines: list[PricedLine] = []
    seen: dict[str, int] = {}
    for number, row in enumerate(rows[1:], start=2):
        if not any(field.strip() for field in row):
            continue
        record = {name: field.strip() for name, field in zip(columns, row, strict=False) if name}
        line = _line(record, number, ",".join(row)[:500])
        if line.key in seen:
            raise LineFileError(f"Rows {seen[line.key]} and {number} have the same item code.")
        seen[line.key] = number
        lines.append(line)
    if not lines:
        raise LineFileError("The file has no lines.")
    return lines
