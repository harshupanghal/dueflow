"""Splitting one bank receipt across invoices: pure money rule (no AI, no I/O)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal


def unallocated(receipt: Decimal, parts: Sequence[Decimal]) -> Decimal | None:
    """What is left of ``receipt`` after ``parts``; ``None`` when they add up to more than it."""
    if not parts or any(p <= 0 for p in parts):
        raise ValueError("a split needs at least one positive part")
    left = receipt - sum(parts, Decimal("0"))
    return left if left >= 0 else None
