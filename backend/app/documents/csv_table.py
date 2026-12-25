"""Rows and named columns of an uploaded CSV file: fixed code, no AI, no I/O.

Shared by the readers of PO and invoice lines, bank statements and supplier quotations; each keeps
its own columns and its own rules about what a valid row is.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Mapping


def rows_of(data: bytes, max_rows: int) -> list[list[str]] | None:
    """The title row and at most ``max_rows`` rows below it, or ``None`` when it is not a CSV."""
    try:
        text = data.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text), strict=True))
    except (UnicodeDecodeError, csv.Error):
        return None
    if "\0" in text or len(rows) < 2 or len(rows) > max_rows + 1:
        return None
    return rows


def columns_of(titles: list[str], known: Mapping[str, tuple[str, ...]]) -> list[str | None]:
    """The known name of each column; case, spaces and punctuation in a title do not matter."""
    plain = ["".join(ch for ch in title.lower() if ch.isalnum()) for title in titles]
    return [next((name for name, spelt in known.items() if p in spelt), None) for p in plain]
