"""PO_INVOICE_QUANTITY: compare the confirmed invoice quantity with the confirmed PO quantity of one line.

Pure function over values already in memory (NFR7.2, NFR5.4): exact decimals, no I/O, no AI, no
prompt text and no date logic (BR5.2). A failed rule is a result, not an error.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.rules.quantity import Quantity, QuantityError, canonical, difference, parse_quantity

RULE_ID = "PO_INVOICE_QUANTITY"


@dataclass(frozen=True)
class LineInput:
    """The confirmed quantities of one matched line, as canonical or raw decimal strings."""

    line_ref: str
    po_quantity: str | None
    invoice_quantity: str | None


@dataclass(frozen=True)
class LineResult:
    rule_id: str
    line_ref: str
    outcome: str  # pass | fail | cannot-determine
    compared_values: dict[str, str]
    missing_items: list[str]


def _parse(text: str | None) -> Quantity | None:
    if text is None:
        return None
    try:
        return parse_quantity(text)
    except QuantityError:
        return None  # never guess: an unreadable input is a missing input


def evaluate_line(line: LineInput) -> LineResult:
    po, invoice = _parse(line.po_quantity), _parse(line.invoice_quantity)
    compared: dict[str, str] = {}
    missing: list[str] = []
    if po is None:
        missing.append(f"po.line.{line.line_ref}.quantity")
    else:
        compared["poQuantity"] = canonical(po)
    if invoice is None:
        missing.append(f"invoice.line.{line.line_ref}.quantity")
    else:
        compared["invoiceQuantity"] = canonical(invoice)
    if po is None or invoice is None:
        return LineResult(RULE_ID, line.line_ref, "cannot-determine", compared, missing)
    compared["difference"] = difference(po, invoice)
    outcome = "pass" if po.value == invoice.value else "fail"
    return LineResult(RULE_ID, line.line_ref, outcome, compared, [])


def evaluate(lines: Iterable[LineInput]) -> list[LineResult]:
    """Results for every line, ordered by line reference so equal inputs give equal results."""
    return [evaluate_line(line) for line in sorted(lines, key=lambda x: x.line_ref)]
