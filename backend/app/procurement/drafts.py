"""Reads the lines of a supplier's PDF or scan and gives them back to be checked. Nothing is saved.

The person corrects what was read and adds it as a file of lines, which is checked like any other.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.documents.service import clean_name
from app.documents.upload import page_file
from app.extraction.page_text import refused_in_words
from app.extraction.page_words import page_words
from app.platform.errors import validation_failed
from app.procurement.page_lines import find_lines
from app.rules.money import line_total, money_text

MAX_PAGES = 20
MAX_SCANS = 5  # reading a scanned page takes seconds, and the person waits for it
MAX_NOT_READ = 50


def read_draft(filename: str, data: bytes) -> dict[str, Any]:
    checked = page_file(data)
    if checked.page_count > MAX_PAGES:
        raise validation_failed("file", f"A quotation can have up to {MAX_PAGES} pages.")
    with refused_in_words(MAX_SCANS):
        pages, scans = page_words(data, checked.mime_type, checked.page_count, MAX_SCANS)
    found = find_lines(pages)
    if not found.lines:
        raise validation_failed(
            "file",
            "No table of lines was found. Its titles must name the item or description, the "
            "quantity and the unit price. Type the lines into a CSV file instead.",
        )
    complete = all(line.quantity and line.unit_price for line in found.lines)
    goods = sum(
        (line_total(Decimal(x.quantity), Decimal(x.unit_price)) for x in found.lines), Decimal(0)
    ) if complete else None  # fmt: skip
    return {
        "fileName": clean_name(filename),
        "pageCount": checked.page_count,
        "scannedPages": scans,
        "emptyPages": found.empty_pages,
        "goods": money_text(goods),
        "lines": [
            {
                "page": line.page,
                "text": line.text,
                "item": line.item,
                "description": line.description,
                "unit": line.unit,
                "quantity": line.quantity,
                "unitPrice": line.unit_price,
                "taxRate": line.tax_rate,
                "check": line.check,
            }
            for line in found.lines
        ],
        "notRead": [{"page": p, "text": t} for p, t in found.not_read[:MAX_NOT_READ]],
    }
