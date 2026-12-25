"""Customer orders as stored, with everything recorded about each; nothing is judged here.

The number of queries does not grow with the number of orders.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.fulfilment.attention import MILESTONES, Milestone
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import (
    AppUser,
    Buyer,
    MaterialLine,
    MaterialList,
    OrderDispatch,
    OrderDispatchLine,
    OrderMilestone,
    OrderSupply,
    SalesOrder,
    SalesOrderLine,
)
from app.procurement.delivery import Delivery, Received, delivery_of
from app.procurement.line_file import item_key


@dataclass(frozen=True)
class Dispatch:
    row: OrderDispatch
    quantities: dict[str, Decimal]  # by item key


@dataclass(frozen=True)
class StoredOrder:
    order: SalesOrder
    buyer_name: str
    assignee: AppUser | None  # None too when the person was removed from the workspace
    lines: list[SalesOrderLine]
    milestones: dict[str, Milestone]
    dispatches: list[Dispatch]
    material_list: MaterialList | None
    material_lines: list[MaterialLine]
    supply_ids: frozenset[str]
    dispatched: Delivery
    delivered: Delivery

    @property
    def id(self) -> str:
        return self.order.sales_order_id


def _grouped[T](rows: Iterable[T], key: str) -> dict[str, list[T]]:
    found: dict[str, list[T]] = defaultdict(list)
    for row in rows:
        found[getattr(row, key)].append(row)
    return found


def _dispatches(
    session: Session, ctx: WorkspaceContext, order_ids: list[str]
) -> dict[str, list[Dispatch]]:
    rows = scoped(session, ctx, OrderDispatch, "dispatch_id").list(
        OrderDispatch.sales_order_id.in_(order_ids),
        OrderDispatch.removed_at.is_(None),
        order_by=(OrderDispatch.dispatched_on, OrderDispatch.added_at),
    )
    quantities: dict[str, dict[str, Decimal]] = defaultdict(dict)
    for dispatch_id, code, quantity in session.execute(
        select(OrderDispatchLine.dispatch_id, SalesOrderLine.code, OrderDispatchLine.quantity)
        .join(SalesOrderLine, SalesOrderLine.line_id == OrderDispatchLine.line_id)
        .where(
            OrderDispatchLine.workspace_id == ctx.workspace_id,
            OrderDispatchLine.dispatch_id.in_([r.dispatch_id for r in rows]),
        )
    ):
        quantities[dispatch_id][item_key(code)] = quantity
    found: dict[str, list[Dispatch]] = defaultdict(list)
    for row in rows:
        found[row.sales_order_id].append(Dispatch(row, quantities[row.dispatch_id]))
    return found


def _latest_materials(
    session: Session, ctx: WorkspaceContext, order_ids: list[str]
) -> dict[str, tuple[MaterialList, list[MaterialLine]]]:
    lists = scoped(session, ctx, MaterialList, "list_id").list(
        MaterialList.sales_order_id.in_(order_ids),
        order_by=(MaterialList.added_at, MaterialList.list_id),
    )
    latest = {m.sales_order_id: m for m in lists}  # the last one added wins
    lines = scoped(session, ctx, MaterialLine, "list_id").list(
        MaterialLine.list_id.in_([m.list_id for m in latest.values()]),
        order_by=MaterialLine.file_row,
    )
    by_list = _grouped(lines, "list_id")
    return {order_id: (m, by_list[m.list_id]) for order_id, m in latest.items()}


def _progress(
    order: SalesOrder, lines: list[SalesOrderLine], moved: list[Received], today: date
) -> Delivery:
    days = (order.due_on - order.ordered_on).days if order.due_on is not None else None
    ordered = {item_key(line.code): line.quantity for line in lines}
    return delivery_of(ordered, order.ordered_on, days, moved, today)


def stored_orders(session: Session, ctx: WorkspaceContext, today: date) -> list[StoredOrder]:
    """Every live order of the workspace, oldest first."""
    orders = scoped(session, ctx, SalesOrder, "sales_order_id").list(
        SalesOrder.removed_at.is_(None), order_by=(SalesOrder.ordered_on, SalesOrder.added_at)
    )
    ids = [o.sales_order_id for o in orders]
    buyers = {
        b.buyer_id: b.name
        for b in scoped(session, ctx, Buyer, "buyer_id").list(
            Buyer.buyer_id.in_({o.buyer_id for o in orders})
        )
    }
    people = {
        u.user_id: u
        for u in scoped(session, ctx, AppUser, "user_id").list(
            AppUser.user_id.in_({o.assignee_id for o in orders if o.assignee_id}),
            AppUser.status == "active",
        )
    }
    lines = _grouped(
        scoped(session, ctx, SalesOrderLine, "line_id").list(
            SalesOrderLine.sales_order_id.in_(ids), order_by=SalesOrderLine.file_row
        ),
        "sales_order_id",
    )
    milestones = _grouped(
        scoped(session, ctx, OrderMilestone, "sales_order_id").list(
            OrderMilestone.sales_order_id.in_(ids)
        ),
        "sales_order_id",
    )
    links = _grouped(
        scoped(session, ctx, OrderSupply, "sales_order_id").list(
            OrderSupply.sales_order_id.in_(ids)
        ),
        "sales_order_id",
    )
    dispatches = _dispatches(session, ctx, ids)
    materials = _latest_materials(session, ctx, ids)
    found = []
    for o in orders:
        steps = {
            m.kind: Milestone(m.kind, m.due_on, m.done_on) for m in milestones[o.sales_order_id]
        }
        moved = dispatches[o.sales_order_id]
        sent = [Received(d.row.dispatched_on, d.quantities) for d in moved]
        arrived = [
            Received(d.row.delivered_on, d.quantities)
            for d in moved
            if d.row.delivered_on is not None
        ]
        own = lines[o.sales_order_id]
        source, needed = materials.get(o.sales_order_id, (None, []))
        found.append(
            StoredOrder(
                o, buyers[o.buyer_id], people.get(o.assignee_id or ""), own,
                {kind: steps[kind] for kind in MILESTONES if kind in steps}, moved, source, needed,
                frozenset(s.purchase_order_id for s in links[o.sales_order_id]),
                _progress(o, own, sent, today), _progress(o, own, arrived, today),
            )
        )  # fmt: skip
    return found
