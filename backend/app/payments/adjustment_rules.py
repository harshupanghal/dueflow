"""What a person may record as an adjustment: pure money rules (no AI, no I/O).

An adjustment is an amount the supplier accepts it will not receive in the bank for an invoice: a
credit note it issued, tax the buyer deducted at source (TDS), or another buyer deduction. The
person types the figure; DueFlow never works out a tax or proposes one. Input is refused rather
than rounded or guessed (``docs/quality/rounding-rule.md``).
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

KIND_LABELS = {
    "credit-note": "Credit note",
    "tds": "TDS",
    "buyer-deduction": "Buyer deduction",
}


def exceeds_total(existing: Sequence[Decimal], new: Decimal, invoice_total: Decimal | None) -> bool:
    """More adjusted away than was invoiced is a typing mistake. An unknown total decides nothing."""
    return invoice_total is not None and sum(existing, new) > invoice_total
