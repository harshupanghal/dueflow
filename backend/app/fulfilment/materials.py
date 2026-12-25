"""Is the material for each order in hand, coming, or short: pure quantity rules (no AI, no I/O).

One kilogram is never counted for two orders. What is in hand goes to the order promised first, and
an order whose material was already recorded as ready keeps its share. What a linked purchase order
still owes is shared the same way among the orders linked to it. This is how DueFlow counts, not a
reservation: nothing is set aside anywhere.

In hand is the workspace's stock count plus everything received after it. An item the count does
not name falls back to what the order's own material list says is available, plus what its linked
purchase orders received after that list; two orders' own lists may then describe the same stock,
which nobody can tell, so it is reported as shared. Quantities are only added together when the
item code and the unit are the same on both sides.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

_NONE = Decimal(0)
Spot = tuple[str, str | None]  # item key and unit


@dataclass(frozen=True)
class Needed:
    key: str
    unit: str | None
    needed: Decimal
    available: Decimal

    @property
    def spot(self) -> Spot:
        return self.key, self.unit


@dataclass(frozen=True)
class SupplyLine:
    unit: str | None
    ordered: Decimal
    received: Sequence[tuple[date, Decimal]]


@dataclass(frozen=True)
class StockCount:
    as_of: date
    quantities: Mapping[Spot, Decimal]


@dataclass(frozen=True)
class OrderNeeds:
    order_id: str
    as_of: date  # the day its own material list was counted
    items: Sequence[Needed]
    supply_ids: Collection[str]  # the purchase orders a person linked to it
    ordered_on: date
    due_on: date | None = None
    settled: bool = False  # its material was recorded as ready, or used
    used_on: date | None = None  # the day the material had left the store at the latest


@dataclass(frozen=True)
class Readiness:
    key: str
    arrived: Decimal  # its share of what was received after the count or list
    coming: Decimal  # its share of what linked purchase orders still owe
    short: Decimal  # needed, and neither in hand nor coming
    status: str  # ready | coming | short
    available: Decimal = _NONE  # its share of the count, or what its own list says
    counted: Decimal | None = None  # the whole stock count; None when the count does not name it
    shared: bool = False  # another order needs it too, and there is no count to share


@dataclass
class _Source:
    left: Decimal
    usable: Callable[[OrderNeeds], bool]

    def take(self, order: OrderNeeds, wanted: Decimal) -> Decimal:
        given = min(self.left, wanted) if self.usable(order) else _NONE
        self.left -= given
        return given


def _taken(sources: Iterable[_Source], order: OrderNeeds, wanted: Decimal) -> Decimal:
    total = _NONE
    for source in sources:
        total += source.take(order, wanted - total)
    return total


def _receipts(lines: Mapping[str, SupplyLine], count: StockCount | None) -> list[_Source]:
    """Every delivery after the count, for anyone; without a count, for the orders linked to it."""
    if count is not None:
        return [
            _Source(quantity, lambda _: True)
            for line in lines.values()
            for day, quantity in line.received
            if day > count.as_of
        ]
    return [
        _Source(quantity, lambda o, day=day, sid=sid: sid in o.supply_ids and day > o.as_of)  # type: ignore[misc]
        for sid, line in lines.items()
        for day, quantity in line.received
    ]


def _owed(lines: Mapping[str, SupplyLine], orders: Sequence[OrderNeeds]) -> list[_Source]:
    """What each linked purchase order still owes; the one the fewest orders wait for goes first."""
    waiting = Counter(sid for o in orders if not o.settled for sid in o.supply_ids)
    return [
        _Source(
            max(line.ordered - sum((q for _, q in line.received), _NONE), _NONE),
            lambda o, sid=sid: sid in o.supply_ids,  # type: ignore[misc]
        )
        for sid, line in sorted(lines.items(), key=lambda entry: waiting[entry[0]])
    ]


def _share_one(
    claims: Sequence[tuple[OrderNeeds, Needed]],
    lines: Mapping[str, SupplyLine],
    count: StockCount | None,
) -> dict[str, Readiness]:
    """One item in one unit. ``claims`` are in the order they are served."""
    spot = claims[0][1].spot
    if count is not None and spot not in count.quantities:
        count = None
    counted = count.quantities[spot] if count else None
    stock = _Source(counted or _NONE, lambda _: True)
    receipts = _receipts(lines, count)
    in_hand = {}
    for order, item in claims:
        if count is None:
            available = item.available
        elif order.used_on is not None and order.used_on <= count.as_of:
            in_hand[order.order_id] = (item.needed, _NONE)  # gone from the store before the count
            continue
        else:
            available = stock.take(order, item.needed)
        arrived = _taken(receipts, order, max(item.needed - available, _NONE))
        in_hand[order.order_id] = (available, arrived)
    owed = _owed(lines, [order for order, _ in claims])
    found = {}
    for order, item in claims:
        available, arrived = in_hand[order.order_id]
        gap = max(item.needed - available - arrived, _NONE)
        coming = _NONE if order.settled else _taken(owed, order, gap)
        found[order.order_id] = Readiness(
            item.key,
            arrived,
            coming,
            short=gap - coming,
            status="short" if gap > coming else "coming" if gap > 0 else "ready",
            available=available,
            counted=counted,
            shared=count is None and len(claims) > 1 and item.available > 0,
        )
    return found


def serving_order(order: OrderNeeds) -> tuple[bool, bool, date, date]:
    """Settled orders keep what they have; then the earliest promise, undated orders last."""
    return not order.settled, order.due_on is None, order.due_on or date.min, order.ordered_on


def share_materials(
    orders: Sequence[OrderNeeds],
    supplies: Mapping[str, Mapping[str, SupplyLine]],
    count: StockCount | None = None,
) -> dict[str, list[Readiness]]:
    """By order id, one result per item in the order's own sequence. ``supplies`` by its id."""
    claims: dict[Spot, list[tuple[OrderNeeds, Needed]]] = {}
    for order in sorted(orders, key=serving_order):
        for item in order.items:
            claims.setdefault(item.spot, []).append((order, item))
    results = {}
    for (key, unit), claimed in claims.items():
        lines = {
            sid: supply[key]
            for sid, supply in supplies.items()
            if key in supply and supply[key].unit == unit
        }
        results[key, unit] = _share_one(claimed, lines, count)
    return {o.order_id: [results[i.spot][o.order_id] for i in o.items] for o in orders}
