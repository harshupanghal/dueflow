"""The field-key catalogue (C9, BR4.1, BR4.2, FR7.1): pure, no I/O.

A key is ``<role>.<name>`` or ``<role>.line.<lineRef>.<name>``. Which fields exist, which of them
affect money and how a typed value is stored are all decided here and nowhere else.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from app.rules.quantity import QuantityError, canonical, parse_quantity

_PRICED_LINE = {
    "quantity": "quantity",
    "unitPrice": "money",
    "lineTotal": "money",
    "taxRate": "rate",
    "taxAmount": "money",
}
LINE_FIELDS: dict[str, dict[str, str]] = {
    "po": _PRICED_LINE,
    "invoice": _PRICED_LINE,
    "delivery": {"deliveredQuantity": "quantity"},
    "receipt": {"receivedQuantity": "quantity"},
}
_TOTALS = {"taxableTotal": "money", "taxTotal": "money", "invoiceTotal": "money"}
HEADER_FIELDS: dict[str, dict[str, str]] = {
    "po": {
        "poReference": "text",
        "poDate": "date",
        "poValidTill": "date",
        "currency": "currency",
        **_TOTALS,
    },
    "invoice": {
        "poReference": "text",
        "invoiceNumber": "text",
        "invoiceDate": "date",
        "paymentDueDate": "date",
        "currency": "currency",
        **_TOTALS,
    },
    "delivery": {"challanNumber": "text", "deliveryDate": "date"},
    "receipt": {"grnNumber": "text", "receiptDate": "date"},
    # What the buyer's email claims. Proposed by AI, used only after a person confirms it;
    # "none" is how a person dismisses a claim.
    "email": {"receivedQuantity": "claim-quantity", "paymentClaim": "claim-payment"},
}
PAYMENT_CLAIMS = ("partial", "full", "none")

_LINE = re.compile(r"(po|invoice|delivery|receipt)\.line\.([^.]{1,40})\.([A-Za-z]+)")
_HEADER = re.compile(r"(po|invoice|delivery|receipt|email)\.([A-Za-z]+)")
_AMOUNT = re.compile(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?")


class FieldError(ValueError):
    """The key is unknown or the text is not valid for it. Carries a user-facing message only."""


def parse_key(key: str) -> tuple[str, str | None, str, str] | None:
    """``(role, lineRef or None, name, kind)`` for a known key, else ``None``."""
    if match := _LINE.fullmatch(key):
        role, ref, name = match.groups()
        kind = LINE_FIELDS[role].get(name)
        return (role, ref, name, kind) if kind else None
    if match := _HEADER.fullmatch(key):
        role, name = match.groups()
        kind = HEADER_FIELDS[role].get(name)
        return (role, None, name, kind) if kind else None
    return None


def is_known(key: str) -> bool:
    return parse_key(key) is not None


def is_money_affecting(key: str) -> bool:
    parsed = parse_key(key)
    if parsed is None:
        return False
    _, _, name, kind = parsed
    return (
        kind in ("quantity", "money", "rate", "currency", "claim-quantity", "claim-payment")
        or name == "paymentDueDate"
    )


def canonical_value(key: str, text: str) -> str:
    """The stored form of ``text`` for ``key``; raise ``FieldError`` when it is not valid."""
    parsed = parse_key(key)
    if parsed is None:
        raise FieldError("That field is not known.")
    kind, cleaned = parsed[3], text.strip()
    if kind == "claim-payment":
        if cleaned.lower() not in PAYMENT_CLAIMS:
            raise FieldError("Enter partial, full or none.")
        return cleaned.lower()
    if kind == "claim-quantity" and cleaned.lower() == "none":
        return "none"
    if kind in ("quantity", "claim-quantity"):
        try:
            return canonical(parse_quantity(text))
        except QuantityError:
            raise FieldError("Enter a quantity with up to 12 digits and 3 decimals.") from None
    if kind in ("money", "rate"):
        if _AMOUNT.fullmatch(cleaned) is None or (kind == "rate" and Decimal(cleaned) > 100):
            raise FieldError(
                "Enter a rate from 0 to 100."
                if kind == "rate"
                else "Enter an amount such as 1250.50, without commas."
            )
        if kind == "money":
            return f"{Decimal(cleaned):.2f}"
        return format(Decimal(cleaned).normalize(), "f")
    if kind == "currency":
        if re.fullmatch(r"[A-Za-z]{3}", cleaned) is None:
            raise FieldError("Enter a 3-letter currency code such as INR.")
        return cleaned.upper()
    if kind == "date":
        try:
            if date.fromisoformat(cleaned).isoformat() != cleaned:
                raise ValueError
        except ValueError:
            raise FieldError("Enter a date as YYYY-MM-DD.") from None
        return cleaned
    if not 1 <= len(cleaned) <= 60:
        raise FieldError("Enter 1 to 60 characters.")
    return cleaned
