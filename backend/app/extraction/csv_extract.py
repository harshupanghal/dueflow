"""The values of a CSV line file, shaped like a provider answer so they are stored the same way.

Every value starts unconfirmed, with its row as the source, like any other extracted value.
"""

from __future__ import annotations

from decimal import Decimal

from app.documents import csv_lines
from app.extraction.provider import ExtractionOutput, RawValue, Usage
from app.platform.job_types import JobFailure
from app.rules import fields


def extract(role: str, data: bytes) -> tuple[ExtractionOutput, list[tuple[str, RawValue | None]]]:
    cells = csv_lines.read(data)
    if cells is None:
        raise JobFailure("document_unreadable")
    values: list[tuple[str, RawValue | None]] = []
    for cell in cells:
        key = f"{role}.line.{cell.line_ref}.{cell.name}"
        try:
            stored = fields.canonical_value(key, cell.text.replace(",", ""))
        except fields.FieldError:
            values.append((key, None))  # an unreadable cell is left for a person, never guessed
            continue
        values.append((key, RawValue(key, stored, 1, cell.row, 1.0)))
    return ExtractionOutput([], [], Usage(0, 0, Decimal("0"))), values
