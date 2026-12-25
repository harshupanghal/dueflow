"""Where each customer order stands: what is stored, shared material, work-centre hours, reasons.

Material and hours are shared among all live orders, so every order is always read, also when the
screen shows one. The same loader serves every view, so they always agree.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.fulfilment.attention import (
    Attention,
    CapacityGap,
    OrderFacts,
    Supply,
    attention_of,
    list_settled_on,
)
from app.fulfilment.materials import (
    Needed,
    OrderNeeds,
    Readiness,
    StockCount,
    SupplyLine,
    share_materials,
)
from app.fulfilment.stored import StoredOrder, stored_orders
from app.inventory.capacity import Hours, Load, Work, loads
from app.inventory.imports import Stock, WorkToDo, latest_stock, latest_work, stated_hours
from app.inventory.matching import KnownOrder, Match, match_order
from app.platform.context import WorkspaceContext
from app.platform.models import MaterialLine, MaterialList, WorkRow
from app.procurement.line_file import item_key
from app.procurement.supply import PlacedOrder, placed_orders


@dataclass(frozen=True)
class Materials:
    source: MaterialList
    lines: list[MaterialLine]
    readiness: list[Readiness]  # one per line, in the same order


@dataclass(frozen=True)
class OrderRecord(StoredOrder):
    materials: Materials | None
    supplies: list[PlacedOrder]
    attention: Attention


@dataclass(frozen=True)
class WorkLoad:
    """The latest work list against the orders it names and the hours of each work centre."""

    matches: list[tuple[WorkRow, Match]]
    loads: dict[str, list[Load]]  # by centre key; only work with a promised date
    hours: dict[str, Hours]
    names: dict[str, str]  # each centre as the list first writes it


@dataclass(frozen=True)
class Workspace:
    orders: list[OrderRecord]
    placed: dict[str, PlacedOrder]
    stock: Stock | None
    work: WorkToDo | None
    load: WorkLoad


def supply_lines(placed: PlacedOrder) -> dict[str, SupplyLine]:
    return {
        line.key: SupplyLine(
            line.unit,
            line.quantity,
            [
                (r.received_on, r.quantities[line.key])
                for r in placed.receipts
                if line.key in r.quantities
            ],
        )
        for line in placed.lines
    }


def _needs(o: StoredOrder) -> OrderNeeds | None:
    if o.material_list is None:
        return None
    as_of = o.material_list.as_of
    steps = o.milestones.values()
    settled_on = list_settled_on(steps, as_of)
    made = o.milestones.get("production-done")
    made_on = made.done_on if made and made.done_on and made.done_on >= as_of else None
    sent_on = o.dispatched.completed_on
    return OrderNeeds(
        o.id,
        as_of,
        [Needed(item_key(m.code), m.unit, m.needed, m.available) for m in o.material_lines],
        o.supply_ids,
        o.order.ordered_on,
        o.order.due_on,
        settled=settled_on is not None or sent_on is not None,
        used_on=min((day for day in (made_on, sent_on) if day), default=None),
    )


def work_left(o: StoredOrder, as_of: date) -> bool:
    """False once the order was sent, or its production was recorded as finished since the list."""
    made = o.milestones.get("production-done")
    finished = made is not None and made.done_on is not None and made.done_on >= as_of
    return o.dispatched.completed_on is None and not finished


def _work_load(
    work: WorkToDo | None, orders: Sequence[StoredOrder], hours: dict[str, Hours]
) -> WorkLoad:
    if work is None:
        return WorkLoad([], {}, hours, {})
    as_of = work.source.as_of
    known = [KnownOrder(o.id, o.order.reference, o.buyer_name) for o in orders]
    by_id = {o.id: o for o in orders}
    matches = [
        (row, match_order(row.order_reference, row.buyer, known)) for row in work.rows if row.hours
    ]
    dated = []
    for row, match in matches:
        order = by_id.get(match.order_id or "")
        if order and order.order.due_on and work_left(order, as_of):
            dated.append(Work(order.id, item_key(row.centre), row.hours, order.order.due_on))
    names: dict[str, str] = {}
    for row, _ in matches:
        names.setdefault(item_key(row.centre), row.centre)
    return WorkLoad(matches, loads(dated, as_of, hours), hours, names)


def _gaps(order_id: str, load: WorkLoad) -> list[CapacityGap]:
    return [
        CapacityGap(load.names[centre], line.short)
        for centre, lines in load.loads.items()
        for line in lines
        if line.order_id == order_id and line.short
    ]


def _record(
    o: StoredOrder,
    readiness: list[Readiness] | None,
    placed: Mapping[str, PlacedOrder],
    load: WorkLoad,
    today: date,
) -> OrderRecord:
    supplies = [p for order_id, p in placed.items() if order_id in o.supply_ids]
    facts = OrderFacts(
        due_on=o.order.due_on,
        dispatched_in_full=o.dispatched.completed_on is not None,
        delivered_in_full=o.delivered.completed_on is not None,
        has_assignee=o.assignee is not None,
        milestones=list(o.milestones.values()),
        materials=readiness or [],
        materials_as_of=o.material_list.as_of if o.material_list else None,
        supplies=[
            Supply(
                s.order.reference,
                s.delivery.expected_on,
                complete=s.delivery.completed_on is not None,
            )
            for s in supplies
        ],
        capacity=_gaps(o.id, load),
    )
    materials = (
        Materials(o.material_list, o.material_lines, readiness or []) if o.material_list else None
    )
    return OrderRecord(
        **vars(o), materials=materials, supplies=supplies, attention=attention_of(facts, today)
    )


def load_workspace(session: Session, ctx: WorkspaceContext, today: date) -> Workspace:
    stored = stored_orders(session, ctx, today)
    placed = placed_orders(session, ctx, today)
    stock = latest_stock(session, ctx)
    work = latest_work(session, ctx)
    needs = [n for n in map(_needs, stored) if n is not None]
    count = StockCount(stock.source.as_of, stock.quantities) if stock else None
    readiness = share_materials(needs, {i: supply_lines(p) for i, p in placed.items()}, count)
    load = _work_load(work, stored, stated_hours(session, ctx))
    orders = [_record(o, readiness.get(o.id), placed, load, today) for o in stored]
    return Workspace(orders, placed, stock, work, load)
