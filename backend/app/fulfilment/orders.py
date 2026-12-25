"""Add, plan, assign and remove customer orders, their material lists and the supplies they wait for.

Everything is typed or uploaded by a person; nothing is read by AI, proposed or sent to a buyer.
Every change locks the order row first and is refused once the order was removed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from sqlalchemy import delete, func
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.documents.csv_table import LineFileError
from app.documents.service import clean_name
from app.fulfilment.line_files import read_materials, read_order_lines
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, not_found, validation_failed
from app.platform.models import (
    AppUser,
    Buyer,
    MaterialLine,
    MaterialList,
    OrderMilestone,
    OrderSupply,
    PurchaseOrder,
    SalesOrder,
    SalesOrderLine,
)
from app.procurement.purchases import clean_text
from app.rules.dates import india_today, parse_date

MAX_SUPPLIES = 20


def live_order(session: Session, ctx: WorkspaceContext, sales_order_id: str) -> SalesOrder:
    """The order, locked, or not found when it is another workspace's or was removed."""
    order = scoped(session, ctx, SalesOrder, "sales_order_id").get(sales_order_id, for_update=True)
    if order is None or order.removed_at is not None:
        raise not_found("The order")
    return order


def past_date(text: str, field: str, now: Clock, earliest: date = date.min) -> date:
    day = parse_date(text, india_today(now()))
    if day is None or day < earliest:
        since = "" if earliest == date.min else f" from {earliest.isoformat()}"
        raise validation_failed(field, f"Enter a date{since} up to today.")
    return day


def _planned_date(text: str | None, field: str, earliest: date) -> date | None:
    """A promised or planned date, which may be in the future; blank means not stated."""
    if not text:
        return None
    day = parse_date(text)
    if day is None or day < earliest:
        raise validation_failed(field, "Enter a date on or after the order date.")
    return day


def add_order(
    session: Session,
    ctx: WorkspaceContext,
    *,
    filename: str,
    data: bytes,
    buyer_id: str,
    reference: str,
    ordered_on: str,
    due_on: str = "",
    now: Clock = utc_now,
) -> str:
    ref_text = clean_text(reference, "reference", 60)
    day = past_date(ordered_on, "orderedOn", now)
    due = _planned_date(due_on.strip(), "dueOn", day)
    try:
        lines = read_order_lines(data)
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc
    # Locking the buyer keeps two uploads of the same order from passing the check together.
    scoped(session, ctx, Buyer, "buyer_id").require(buyer_id, for_update=True, what="The buyer")
    if scoped(session, ctx, SalesOrder, "sales_order_id").list(
        SalesOrder.buyer_id == buyer_id,
        func.lower(SalesOrder.reference) == func.lower(ref_text),
        SalesOrder.removed_at.is_(None),
        limit=1,
    ):
        raise conflict("duplicate", "This buyer's order with that number is already added.")
    order_id = new_id()
    session.add(
        SalesOrder(
            sales_order_id=order_id,
            workspace_id=ctx.workspace_id,
            buyer_id=buyer_id,
            reference=ref_text,
            ordered_on=day,
            due_on=due,
            original_name=clean_name(filename),
            added_by=ctx.user_id or "",
            added_at=now(),
        )
    )
    session.flush()
    session.add_all(
        SalesOrderLine(
            line_id=new_id(),
            workspace_id=ctx.workspace_id,
            sales_order_id=order_id,
            file_row=line.row,
            code=line.code,
            description=line.description,
            unit=line.unit,
            quantity=line.quantity,
            raw_row=line.raw_row,
        )
        for line in lines
    )
    session.flush()
    record(session, ctx, "sales-order-added", ref=("sales_order", order_id), now=now)
    return order_id


def remove_order(
    session: Session, ctx: WorkspaceContext, sales_order_id: str, *, now: Clock = utc_now
) -> None:
    order = live_order(session, ctx, sales_order_id)
    order.removed_by = ctx.user_id
    order.removed_at = now()
    record(session, ctx, "sales-order-removed", ref=("sales_order", sales_order_id), now=now)


def set_plan(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    *,
    due_on: str | None,
    milestones: Mapping[str, tuple[str | None, str | None]],
    now: Clock = utc_now,
) -> None:
    """Replace the promised date and every planned step (its planned date and the date done)."""
    order = live_order(session, ctx, sales_order_id)
    order.due_on = _planned_date(due_on, "dueOn", order.ordered_on)
    session.execute(
        delete(OrderMilestone).where(
            OrderMilestone.workspace_id == ctx.workspace_id,
            OrderMilestone.sales_order_id == sales_order_id,
        )
    )
    for kind, (planned, done) in milestones.items():
        due = _planned_date(planned, "milestones", order.ordered_on)
        done_on = past_date(done, "milestones", now) if done else None
        if due or done_on:
            session.add(
                OrderMilestone(
                    sales_order_id=sales_order_id,
                    kind=kind,
                    workspace_id=ctx.workspace_id,
                    due_on=due,
                    done_on=done_on,
                )
            )
    session.flush()
    record(session, ctx, "sales-order-planned", ref=("sales_order", sales_order_id), now=now)


def assign(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    user_id: str | None,
    *,
    now: Clock = utc_now,
) -> None:
    order = live_order(session, ctx, sales_order_id)
    if user_id is not None:
        member = scoped(session, ctx, AppUser, "user_id").get(user_id)
        if member is None or member.status != "active":
            raise not_found("The person")
    order.assignee_id = user_id
    session.flush()
    record(session, ctx, "sales-order-assigned", ref=("sales_order", sales_order_id), now=now)


def import_materials(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    *,
    filename: str,
    data: bytes,
    as_of: str,
    now: Clock = utc_now,
) -> None:
    day = past_date(as_of, "asOf", now)
    try:
        lines = read_materials(data)
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc
    live_order(session, ctx, sales_order_id)
    list_id = new_id()
    session.add(
        MaterialList(
            list_id=list_id,
            workspace_id=ctx.workspace_id,
            sales_order_id=sales_order_id,
            as_of=day,
            original_name=clean_name(filename),
            added_by=ctx.user_id or "",
            added_at=now(),
        )
    )
    session.flush()
    session.add_all(
        MaterialLine(
            list_id=list_id,
            file_row=line.row,
            workspace_id=ctx.workspace_id,
            code=line.code,
            description=line.description,
            unit=line.unit,
            needed=line.needed,
            available=line.available,
        )
        for line in lines
    )
    session.flush()
    record(session, ctx, "materials-imported", ref=("material_list", list_id), now=now)


def set_supplies(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    purchase_order_ids: Sequence[str],
    *,
    now: Clock = utc_now,
) -> None:
    """Replace the purchase orders this order waits for."""
    live_order(session, ctx, sales_order_id)
    wanted = set(purchase_order_ids)
    if len(wanted) > MAX_SUPPLIES:
        raise validation_failed("orderIds", f"Choose up to {MAX_SUPPLIES} purchase orders.")
    known = scoped(session, ctx, PurchaseOrder, "order_id").list(
        PurchaseOrder.order_id.in_(wanted), PurchaseOrder.removed_at.is_(None)
    )
    if len(known) != len(wanted):
        raise not_found("The purchase order")
    session.execute(
        delete(OrderSupply).where(
            OrderSupply.workspace_id == ctx.workspace_id,
            OrderSupply.sales_order_id == sales_order_id,
        )
    )
    session.add_all(
        OrderSupply(
            sales_order_id=sales_order_id,
            purchase_order_id=order_id,
            workspace_id=ctx.workspace_id,
        )
        for order_id in sorted(wanted)
    )
    session.flush()
    record(session, ctx, "supplies-linked", ref=("sales_order", sales_order_id), now=now)
