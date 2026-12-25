"""Stock exports (CSV or Tally's XML) and work lists from CSV files: fixed code, no AI, no I/O.

Read with the same strict rules as every other file: a row that cannot be read exactly refuses the
whole file and is named. A stock export may list one item once per location; those rows add up.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal

from app.documents import tally
from app.documents.csv_table import LineFileError, Record, records_in, records_of
from app.procurement.line_file import ITEM_COLUMNS, item_fields, item_key, quantity_field

MAX_ROWS = 5000

_STOCK_COLUMNS = {
    **ITEM_COLUMNS,
    "quantity": (
        "quantity", "qty", "instock", "stock", "onhand", "available", "closingstock", "closingqty",
        "closingbalance", "balance",
    ),
    "location": ("location", "store", "godown", "warehouse", "bin"),
}  # fmt: skip
_WORK_COLUMNS = {
    "order": ("order", "orderno", "ordernumber", "salesorder", "po", "pono", "ponumber"),
    "workCentre": ("workcentre", "workcenter", "machine", "station", "process", "line"),
    "hours": ("hours", "hrs", "hoursleft", "hourstogo", "remaininghours"),
    "buyer": ("buyer", "customer", "party"),
}


@dataclass(frozen=True)
class StockLine:
    code: str
    description: str | None
    unit: str | None
    location: str | None
    quantity: Decimal
    row: int


@dataclass(frozen=True)
class WorkLine:
    order_reference: str
    buyer: str | None
    centre: str
    hours: Decimal
    row: int


def _stock_records(data: bytes) -> Iterator[Record]:
    required = ("item", "quantity")
    if not tally.is_tally(data):
        return records_of(data, MAX_ROWS, _STOCK_COLUMNS, required)
    rows = tally.stock_rows(data)
    if len(rows) > MAX_ROWS + 1:
        raise LineFileError(f"The file has more than {MAX_ROWS} items.")
    return records_in(rows, _STOCK_COLUMNS, required)


def read_stock(data: bytes) -> list[StockLine]:
    lines = []
    seen: dict[tuple[str, str | None, str], int] = {}
    for r in _stock_records(data):
        code, description, unit = item_fields(r)
        location = _optional(r, "location")
        place = (item_key(code), unit, item_key(location or ""))
        if place in seen:
            raise LineFileError(
                f"Rows {seen[place]} and {r.row} count the same item in the same place."
            )
        seen[place] = r.row
        quantity = quantity_field(r, "quantity", allow_zero=True)
        lines.append(StockLine(code, description, unit, location, quantity, r.row))
    return lines


def read_work(data: bytes) -> list[WorkLine]:
    return [
        WorkLine(
            _required(r, "order", "order number"),
            _optional(r, "buyer"),
            _required(r, "workCentre", "work centre"),
            quantity_field(r, "hours", allow_zero=True),
            r.row,
        )
        for r in records_of(data, MAX_ROWS, _WORK_COLUMNS, ("order", "workCentre", "hours"))
    ]


def _optional(record: Record, name: str) -> str | None:
    text = record.fields.get(name, "")
    if len(text) > 120:
        raise LineFileError(f"Row {record.row}: the {name} is too long.")
    return text or None


def _required(record: Record, name: str, words: str) -> str:
    text = record.fields.get(name, "")
    if not 1 <= len(text) <= 60:
        raise LineFileError(f"Row {record.row}: the {words} is missing or too long.")
    return text
