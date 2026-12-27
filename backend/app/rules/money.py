"""Money arithmetic (FR8.3, NFR7): exact decimals, half-up to 2 places, no tolerance.

The rule is recorded in ``docs/quality/rounding-rule.md``. Pure: no I/O, no AI, no floats.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

_PAISA = Decimal("0.01")
_PLAIN = re.compile(r"[0-9]{1,10}(\.[0-9]+)?")


def round_money(value: Decimal) -> Decimal:
    return value.quantize(_PAISA, rounding=ROUND_HALF_UP)


def line_total(quantity: Decimal, unit_price: Decimal) -> Decimal:
    return round_money(quantity * unit_price)


def tax_amount(total: Decimal, rate_percent: Decimal) -> Decimal:
    return round_money(total * rate_percent / 100)


def money_text(value: Decimal | None) -> str | None:
    """As responses carry it: plain digits with 2 decimals; an unknown amount stays unknown."""
    return None if value is None else f"{value:.2f}"


def parse_amount(text: str, *, places: int = 2, allow_zero: bool = False) -> Decimal | None:
    """An amount a person or a file states in plain digits, else ``None``: refused, never rounded."""
    cleaned = text.strip()
    if not _PLAIN.fullmatch(cleaned) or len(cleaned.partition(".")[2]) > places:
        return None
    amount = Decimal(cleaned)
    return amount if amount > 0 or allow_zero else None


def grouped(amount: Decimal) -> str:
    """For a sentence: two decimals, digits grouped the Indian way (1020700 becomes 10,20,700.00)."""
    sign, (whole, cents) = "-" if amount < 0 else "", f"{abs(amount):.2f}".split(".")
    groups, head = [whole[-3:]], whole[:-3]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}{','.join(groups)}.{cents}"
