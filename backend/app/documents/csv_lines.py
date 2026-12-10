"""PO or invoice lines from a CSV file (FR4.2): fixed code, no AI, no I/O.

The first row names the columns. A line column and a quantity column are required; unit price,
line total, tax rate and tax amount are read when present. Other columns are ignored. Each row is
kept as the quoted source of the values read from it.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

MIME_TYPE = "text/csv"
MAX_ROWS = 200
_COLUMNS = {
    "line": ("line", "lineref", "lineno", "linenumber"),
    "quantity": ("quantity", "qty"),
    "unitPrice": ("unitprice",),
    "lineTotal": ("linetotal",),
    "taxRate": ("taxrate",),
    "taxAmount": ("taxamount",),
}


@dataclass(frozen=True)
class Cell:
    line_ref: str
    name: str
    text: str
    row: str


def _column(title: str) -> str | None:
    plain = "".join(ch for ch in title.lower() if ch.isalnum())
    return next((name for name, titles in _COLUMNS.items() if plain in titles), None)


def read(data: bytes) -> list[Cell] | None:
    """The cells of a line file, or ``None`` when ``data`` is not one."""
    try:
        text = data.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text), strict=True))
    except (UnicodeDecodeError, csv.Error):
        return None
    if "\0" in text or len(rows) < 2 or len(rows) > MAX_ROWS + 1:
        return None
    columns = [_column(title) for title in rows[0]]
    named = [c for c in columns if c]
    if "line" not in named or "quantity" not in named or len(named) != len(set(named)):
        return None
    cells: list[Cell] = []
    seen: set[str] = set()
    for row in rows[1:]:
        if not any(field.strip() for field in row):
            continue
        record = {name: field.strip() for name, field in zip(columns, row, strict=False) if name}
        ref = record.pop("line", "")
        if not ref or len(ref) > 40 or "." in ref or ref in seen:
            return None
        seen.add(ref)
        quoted = ",".join(row)[:500]
        cells += [Cell(ref, name, value, quoted) for name, value in record.items() if value]
    return cells or None
