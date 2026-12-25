"""PO or invoice lines from a CSV file (FR4.2): fixed code, no AI, no I/O.

The first row names the columns. A line column and a quantity column are required; unit price,
line total, tax rate and tax amount are read when present. Other columns are ignored. Each row is
kept as the quoted source of the values read from it.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.documents.csv_table import columns_of, rows_of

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


def read(data: bytes) -> list[Cell] | None:
    """The cells of a line file, or ``None`` when ``data`` is not one."""
    rows = rows_of(data, MAX_ROWS)
    if rows is None:
        return None
    columns = columns_of(rows[0], _COLUMNS)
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
