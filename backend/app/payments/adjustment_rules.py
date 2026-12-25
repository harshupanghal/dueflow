"""What a person may record as an adjustment: pure money and date rules (no AI, no I/O).

An adjustment is an amount the supplier accepts it will not receive in the bank for an invoice: a
credit note it issued, tax the buyer deducted at source (TDS), or another buyer deduction. The
person types the figure; DueFlow never works out a tax or proposes one. Input is refused rather
than rounded or guessed (``docs/quality/rounding-rule.md``).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

KIND_LABELS = {
    "credit-note": "Credit note",
    "tds": "TDS",
    "buyer-deduction": "Buyer deduction",
}
_AMOUNT = re.compile(r"[0-9]{1,10}(\.[0-9]{1,2})?")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def parse_amount(text: str) -> Decimal | None:
    """A positive amount in plain digits with at most 2 decimal places, else ``None``."""
    cleaned = text.strip()
    if not _AMOUNT.fullmatch(cleaned):
        return None
    amount = Decimal(cleaned)
    return amount if amount > 0 else None


def parse_date(text: str, today: date) -> date | None:
    """An ISO date up to and including ``today``, else ``None``."""
    if not _ISO_DATE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed <= today else None


def exceeds_total(existing: Sequence[Decimal], new: Decimal, invoice_total: Decimal | None) -> bool:
    """More adjusted away than was invoiced is a typing mistake. An unknown total decides nothing."""
    return invoice_total is not None and sum(existing, new) > invoice_total
