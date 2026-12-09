"""Quantity value type (BR4.2, BR5.2, NFR7.1, NFR7.2). Pure: no I/O, no AI, no floats.

A quantity is a non-negative decimal string with 1 to 12 integer digits and at most 3 fraction
digits, no sign, no leading zeros except a single 0. The canonical form drops trailing fraction
zeros, so equal quantities spelled differently compare and hash equally.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

_PATTERN = re.compile(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,3})?")


class QuantityError(ValueError):
    """The text is not a valid quantity."""


@dataclass(frozen=True)
class Quantity:
    value: Decimal


def parse_quantity(text: str) -> Quantity:
    """Parse ``text`` strictly; raise ``QuantityError`` for anything outside the rule."""
    if not isinstance(text, str) or _PATTERN.fullmatch(text) is None:
        raise QuantityError("not a valid quantity")
    return Quantity(Decimal(text).normalize())


def _format(value: Decimal) -> str:
    return format(value.normalize(), "f")


def canonical(quantity: Quantity) -> str:
    """The stored form: plain digits, trailing fraction zeros removed."""
    return _format(quantity.value)


def difference(po: Quantity, invoice: Quantity) -> str:
    """Invoice minus PO as an exact signed decimal string (no rounding is needed)."""
    return _format(invoice.value - po.value)
