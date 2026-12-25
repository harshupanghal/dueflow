"""Rows and named columns of an uploaded CSV file: fixed code, no AI, no I/O.

Shared by the readers of PO and invoice lines, bank statements and supplier quotations; each keeps
its own columns and its own rules about what a valid row is.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass


class LineFileError(ValueError):
    """Why a file was refused, in words for the person who uploaded it."""


@dataclass(frozen=True)
class Record:
    row: int  # as a spreadsheet numbers it: the titles are row 1
    fields: dict[str, str]  # by known column name, trimmed
    raw: str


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


def records_of(
    data: bytes, max_rows: int, known: Mapping[str, tuple[str, ...]], required: Collection[str]
) -> Iterator[Record]:
    """Every row that is not blank; the whole file is refused when it cannot be read as asked."""
    rows = rows_of(data, max_rows)
    if rows is None:
        raise LineFileError(f"The file is not a CSV with a title row and 1 to {max_rows} lines.")
    yield from records_in(rows, known, required)


def records_in(
    rows: list[list[str]], known: Mapping[str, tuple[str, ...]], required: Collection[str]
) -> Iterator[Record]:
    """The same for rows that were already taken out of a file."""
    columns = columns_of(rows[0], known)
    named = [c for c in columns if c]
    if any(c not in named for c in required) or len(named) != len(set(named)):
        names = ", ".join(_words(name) for name in required)
        raise LineFileError(f"The first row must name these columns, each once: {names}.")
    filled = [(n, row) for n, row in enumerate(rows[1:], start=2) if any(f.strip() for f in row)]
    if not filled:
        raise LineFileError("The file has no lines.")
    for number, row in filled:
        fields = {name: f.strip() for name, f in zip(columns, row, strict=False) if name}
        yield Record(number, fields, ",".join(row)[:500])


def _words(name: str) -> str:
    return "".join(f" {ch.lower()}" if ch.isupper() else ch for ch in name)
