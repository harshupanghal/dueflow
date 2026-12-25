"""Check a purchase order against the quotation it was placed on: pure rules (no AI, no I/O).

Exact comparison, no tolerance. A finding says what differs, not who is wrong: a lower quantity may
be deliberate. Prices are only compared when both sides name the same unit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.procurement.line_file import PricedLine
from app.rules.money import line_total


@dataclass(frozen=True)
class Finding:
    kind: str
    item: str | None = None
    quoted: Decimal | str | None = None
    ordered: Decimal | str | None = None
    cost_difference: Decimal | None = None  # ordered minus quoted, at the ordered quantity


def _line_findings(ordered: PricedLine, quoted: PricedLine) -> list[Finding]:
    item = ordered.code
    if ordered.unit != quoted.unit:
        return [Finding("unit-differs", item, quoted.unit, ordered.unit)]
    found = []
    if ordered.unit_price != quoted.unit_price:
        extra = line_total(ordered.quantity, ordered.unit_price) - line_total(
            ordered.quantity, quoted.unit_price
        )
        kind = "price-higher" if ordered.unit_price > quoted.unit_price else "price-lower"
        found.append(Finding(kind, item, quoted.unit_price, ordered.unit_price, extra))
    if ordered.quantity != quoted.quantity:
        found.append(Finding("quantity-differs", item, quoted.quantity, ordered.quantity))
    if ordered.tax_rate != quoted.tax_rate:
        found.append(Finding("tax-differs", item, quoted.tax_rate, ordered.tax_rate))
    return found


def check_order(
    order: Sequence[PricedLine],
    quote: Sequence[PricedLine],
    order_date: date,
    valid_until: date | None,
) -> list[Finding]:
    """Everything that differs; an empty list means the order matches the quotation exactly."""
    found: list[Finding] = []
    if valid_until is not None and order_date > valid_until:
        found.append(
            Finding("quote-expired", None, valid_until.isoformat(), order_date.isoformat())
        )
    quoted = {line.key: line for line in quote}
    ordered = {line.key for line in order}
    for line in order:
        match = quoted.get(line.key)
        found += _line_findings(line, match) if match else [Finding("not-quoted", line.code)]
    found += [Finding("not-ordered", line.code) for line in quote if line.key not in ordered]
    return found
