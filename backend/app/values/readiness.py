"""Field-key catalogue, value validation and readiness (BR4.1, BR4.2, BR4.5, BR5.1): pure, no I/O.

U1 reads two kinds of field: ``<role>.poReference`` and ``<role>.line.<lineRef>.quantity`` where role
is ``po`` or ``invoice``. The money-affecting flag comes from this catalogue, never from a caller.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.platform.errors import validation_failed
from app.rules.quantity import QuantityError, canonical, parse_quantity

_LINE_QUANTITY = re.compile(r"(po|invoice)\.line\.(.+)\.quantity")
_REFERENCE = re.compile(r"(po|invoice)\.poReference")
CONFIRMED_STATUSES = frozenset({"confirmed", "corrected"})


@dataclass(frozen=True)
class ValueState:
    field_key: str
    money_affecting: bool
    status: str


@dataclass(frozen=True)
class Readiness:
    unconfirmed: list[str]
    unmatched: list[str]
    has_lines: bool

    @property
    def ready(self) -> bool:
        return self.has_lines and not self.unconfirmed and not self.unmatched


def line_ref_of(field_key: str) -> tuple[str, str] | None:
    """``(role, lineRef)`` for a line quantity key, else ``None``."""
    match = _LINE_QUANTITY.fullmatch(field_key)
    return (match.group(1), match.group(2)) if match else None


def is_known(field_key: str) -> bool:
    return line_ref_of(field_key) is not None or _REFERENCE.fullmatch(field_key) is not None


def is_money_affecting(field_key: str) -> bool:
    return line_ref_of(field_key) is not None


def validate_value_text(field_key: str, text: str) -> str:
    """The stored form of a typed value, or a 422 naming the ``value`` field."""
    if line_ref_of(field_key) is not None:
        try:
            return canonical(parse_quantity(text))
        except QuantityError:
            raise validation_failed(
                "value", "Enter a quantity with up to 12 digits and 3 decimals."
            ) from None
    if _REFERENCE.fullmatch(field_key):
        cleaned = text.strip()
        if not 1 <= len(cleaned) <= 60:
            raise validation_failed("value", "Enter 1 to 60 characters.")
        return cleaned
    raise validation_failed("fieldKey", "That field is not known.")


def assess(values: list[ValueState]) -> Readiness:
    """Which money-affecting values are unconfirmed and which PO or invoice lines have no partner."""
    unconfirmed = sorted(
        v.field_key for v in values if v.money_affecting and v.status not in CONFIRMED_STATUSES
    )
    po_lines: set[str] = set()
    invoice_lines: set[str] = set()
    for v in values:
        parsed = line_ref_of(v.field_key)
        if parsed is not None:
            (po_lines if parsed[0] == "po" else invoice_lines).add(parsed[1])
    return Readiness(unconfirmed, sorted(po_lines ^ invoice_lines), bool(po_lines))
