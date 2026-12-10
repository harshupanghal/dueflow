"""Money arithmetic (FR8.3, NFR7): exact decimals, half-up to 2 places, no tolerance.

The rule is recorded in ``docs/quality/rounding-rule.md``. Pure: no I/O, no AI, no floats.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

_PAISA = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    return value.quantize(_PAISA, rounding=ROUND_HALF_UP)


def line_total(quantity: Decimal, unit_price: Decimal) -> Decimal:
    return round_money(quantity * unit_price)


def tax_amount(total: Decimal, rate_percent: Decimal) -> Decimal:
    return round_money(total * rate_percent / 100)
