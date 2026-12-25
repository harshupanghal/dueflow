"""Is the material for an order in hand, coming, or short: pure quantity rules (no AI, no I/O).

A material list says what was needed and available on its date. Goods that linked purchase orders
received after that date are added to what is available; what they still owe is what is coming.
Goods received up to that date are taken to be in the list already. Quantities are only added
together when the item code and the unit are the same on both sides.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

_NONE = Decimal(0)


@dataclass(frozen=True)
class Needed:
    key: str
    unit: str | None
    needed: Decimal
    available: Decimal


@dataclass(frozen=True)
class SupplyLine:
    unit: str | None
    ordered: Decimal
    received: Sequence[tuple[date, Decimal]]


@dataclass(frozen=True)
class Readiness:
    key: str
    arrived: Decimal  # received from linked orders after the list's date
    coming: Decimal  # still owed by linked orders
    short: Decimal  # needed, and neither in hand nor coming

    status: str  # ready | coming | short


def readiness(
    needed: Iterable[Needed], as_of: date, supplies: Sequence[Mapping[str, SupplyLine]]
) -> list[Readiness]:
    found = []
    for item in needed:
        lines = [
            supply[item.key]
            for supply in supplies
            if item.key in supply and supply[item.key].unit == item.unit
        ]
        arrived = sum((q for s in lines for day, q in s.received if day > as_of), _NONE)
        coming = sum(
            (max(s.ordered - sum((q for _, q in s.received), _NONE), _NONE) for s in lines), _NONE
        )
        gap = max(item.needed - item.available - arrived, _NONE)
        short = max(gap - coming, _NONE)
        status = "short" if short > 0 else "coming" if gap > 0 else "ready"
        found.append(Readiness(item.key, arrived, coming, short, status))
    return found
