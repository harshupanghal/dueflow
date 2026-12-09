"""Exact money arithmetic for the generator (BR2.3, NFR7.1). Decimal only; no binary floating point.

This is deliberately a second implementation, independent of ``fixture_checks.money``: the generator
computes every printed amount here and the checks recompute it there, so the two must agree.
Rule: amounts have 2 decimals; line total = quantity x unit price; tax per line = line total x rate / 100
rounded half up to 2 decimals; taxable total = sum of line totals; tax total = sum of line taxes.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")


def dec(text: str) -> Decimal:
    return Decimal(text)


def round_cents(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def line_total(quantity: str, unit_price: str) -> Decimal:
    return round_cents(dec(quantity) * dec(unit_price))


def line_tax(total: Decimal, rate_percent: str) -> Decimal:
    return round_cents((total * dec(rate_percent)).scaleb(-2))  # exact division by 100


def totals(
    line_totals: list[Decimal], line_taxes: list[Decimal]
) -> tuple[Decimal, Decimal, Decimal]:
    taxable = round_cents(sum(line_totals, Decimal(0)))
    tax = round_cents(sum(line_taxes, Decimal(0)))
    return taxable, tax, taxable + tax


def fmt(value: Decimal) -> str:
    """Two decimals, no grouping."""
    return f"{round_cents(value):f}"
