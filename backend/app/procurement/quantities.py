"""Quantities a person typed against the items of an order: what arrived, or what was sent."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal

from app.platform.errors import validation_failed
from app.procurement.line_file import item_key
from app.rules.quantity import QuantityError, parse_quantity


def typed_quantities(
    line_ids: Mapping[str, str], typed: Sequence[tuple[str, str]]
) -> dict[str, tuple[str, Decimal]]:
    """The order line and quantity by item key, given the line id of each item code."""
    by_key = {item_key(code): line_id for code, line_id in line_ids.items()}
    found: dict[str, tuple[str, Decimal]] = {}
    for item, text in typed:
        key = item_key(item)
        if key not in by_key or key in found:
            raise validation_failed("lines", "Name each item once, as on the order.")
        try:
            quantity = parse_quantity(text.strip()).value
        except QuantityError:
            quantity = Decimal(0)
        if quantity <= 0:
            raise validation_failed("lines", f"Enter the quantity of {item} in digits above zero.")
        found[key] = (by_key[key], quantity)
    if not found:
        raise validation_failed("lines", "Enter the quantity of at least one item.")
    return found
