"""Was an order delivered in full and on time: pure date and quantity rules (no AI, no I/O).

The expected date is the order date plus the days the supplier quoted, in calendar days. When the
quotation does not state them there is no expected date, and nothing is called late. An order is
complete on the day its last item reached the ordered quantity. These are facts for a person to
read; nothing here scores or predicts a supplier.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

TIMINGS = ("on-time", "late", "overdue", "due", "no-date")


@dataclass(frozen=True)
class Received:
    received_on: date
    quantities: Mapping[str, Decimal]  # by item key


@dataclass(frozen=True)
class Delivery:
    status: str  # waiting | part-received | received
    timing: str  # one of TIMINGS
    expected_on: date | None
    completed_on: date | None
    days_late: int | None  # negative when early; None while still due or without a date
    received: dict[str, Decimal]


def _completed_on(ordered: Mapping[str, Decimal], receipts: Sequence[Received]) -> date | None:
    so_far = dict.fromkeys(ordered, Decimal(0))
    for receipt in sorted(receipts, key=lambda r: r.received_on):
        for key, quantity in receipt.quantities.items():
            so_far[key] += quantity
        if all(so_far[key] >= wanted for key, wanted in ordered.items()):
            return receipt.received_on
    return None


def _timing(expected: date | None, completed: date | None, today: date) -> tuple[str, int | None]:
    if expected is None:
        return "no-date", None
    days = ((completed or today) - expected).days
    if completed is not None:
        return ("late" if days > 0 else "on-time"), days
    return ("overdue", days) if days > 0 else ("due", None)


def delivery_of(
    ordered: Mapping[str, Decimal],
    ordered_on: date,
    delivery_days: int | None,
    receipts: Sequence[Received],
    today: date,
) -> Delivery:
    expected = ordered_on + timedelta(days=delivery_days) if delivery_days is not None else None
    completed = _completed_on(ordered, receipts)
    timing, days_late = _timing(expected, completed, today)
    return Delivery(
        status="received" if completed else "part-received" if receipts else "waiting",
        timing=timing,
        expected_on=expected,
        completed_on=completed,
        days_late=days_late,
        received={
            key: sum((r.quantities.get(key, Decimal(0)) for r in receipts), Decimal(0))
            for key in ordered
        },
    )


def tally(deliveries: Iterable[Delivery]) -> dict[str, int]:
    counts = dict.fromkeys(TIMINGS, 0)
    for delivery in deliveries:
        counts[delivery.timing] += 1
    return counts
