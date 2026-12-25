"""Customer-order routes: what buyers ordered, what was sent, and what needs attention and why."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, UploadFile

from app.documents.pdf_check import MAX_BYTES
from app.fulfilment import dispatches, orders
from app.fulfilment.schemas import (
    AssigneeBody,
    DeliveryBody,
    DispatchBody,
    PlacedOrderList,
    PlanBody,
    SalesOrderList,
    SalesOrderView,
    SuppliesBody,
)
from app.fulfilment.view import list_orders, order_view
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.authz import authorize
from app.platform.errors import AppError
from app.procurement.supply import placed_order_view, placed_orders
from app.rules.dates import india_today

router = APIRouter()

Text = Annotated[str, Form(max_length=500)]  # the service sets each field's own limit
Upload = Annotated[UploadFile, File()]


def _bytes(file: UploadFile) -> bytes:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("payload_too_large", "The file is too large.")
    return data


def _today(clock: ClockDep) -> date:
    return india_today(clock())


@router.get("/orders", response_model=SalesOrderList, name="list_sales_orders")
def get_orders(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return list_orders(s, auth.ctx, today=_today(clock))


@router.post("/orders", status_code=201, response_model=SalesOrderView, name="add_sales_order")
def add_order(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    buyerId: Text,  # noqa: N803 - contract field name
    reference: Text,
    orderedOn: Text,  # noqa: N803
    dueOn: Text = "",  # noqa: N803
) -> dict[str, Any]:
    data = _bytes(file)
    with db.begin() as s:
        order_id = orders.add_order(
            s, auth.ctx, filename=file.filename or "", data=data, buyer_id=buyerId,
            reference=reference, ordered_on=orderedOn, due_on=dueOn, now=clock,
        )  # fmt: skip
        return order_view(s, auth.ctx, order_id, today=_today(clock))


@router.get("/orders/{sales_order_id}", response_model=SalesOrderView, name="get_sales_order")
def get_order(sales_order_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.delete("/orders/{sales_order_id}", status_code=204, name="remove_sales_order")
def remove_order(sales_order_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> None:
    with db.begin() as s:
        orders.remove_order(s, auth.ctx, sales_order_id, now=clock)


@router.put("/orders/{sales_order_id}/plan", response_model=SalesOrderView, name="plan_sales_order")
def put_plan(
    sales_order_id: str, body: PlanBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    steps: dict[str, tuple[str | None, str | None]] = {
        m.kind: (m.dueOn, m.doneOn) for m in body.milestones
    }
    with db.begin() as s:
        orders.set_plan(s, auth.ctx, sales_order_id, due_on=body.dueOn, milestones=steps, now=clock)
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.put(
    "/orders/{sales_order_id}/assignee", response_model=SalesOrderView, name="assign_sales_order"
)
def put_assignee(
    sales_order_id: str, body: AssigneeBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    if body.userId not in (None, auth.ctx.user_id):
        authorize(db, auth.ctx, "manage-users", now=clock)
    with db.begin() as s:
        orders.assign(s, auth.ctx, sales_order_id, body.userId, now=clock)
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.post(
    "/orders/{sales_order_id}/dispatches",
    status_code=201,
    response_model=SalesOrderView,
    name="record_dispatch",
)
def post_dispatch(
    sales_order_id: str, body: DispatchBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        dispatches.record_dispatch(
            s, auth.ctx, sales_order_id, dispatched_on=body.dispatchedOn, reference=body.reference,
            quantities=[(line.item, line.quantity) for line in body.lines], now=clock,
        )  # fmt: skip
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.put(
    "/orders/{sales_order_id}/dispatches/{dispatch_id}/delivery",
    response_model=SalesOrderView,
    name="record_dispatch_delivery",
)
def put_delivery(
    sales_order_id: str,
    dispatch_id: str,
    body: DeliveryBody,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
) -> dict[str, Any]:
    with db.begin() as s:
        dispatches.record_delivery(
            s, auth.ctx, sales_order_id, dispatch_id,
            delivered_on=body.deliveredOn, reference=body.reference, now=clock,
        )  # fmt: skip
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.delete(
    "/orders/{sales_order_id}/dispatches/{dispatch_id}",
    response_model=SalesOrderView,
    name="remove_dispatch",
)
def delete_dispatch(
    sales_order_id: str, dispatch_id: str, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        dispatches.remove_dispatch(s, auth.ctx, sales_order_id, dispatch_id, now=clock)
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.post(
    "/orders/{sales_order_id}/materials",
    status_code=201,
    response_model=SalesOrderView,
    name="import_materials",
)
def post_materials(
    sales_order_id: str,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    asOf: Text,  # noqa: N803 - contract field name
) -> dict[str, Any]:
    data = _bytes(file)
    with db.begin() as s:
        orders.import_materials(
            s, auth.ctx, sales_order_id,
            filename=file.filename or "", data=data, as_of=asOf, now=clock,
        )  # fmt: skip
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.put(
    "/orders/{sales_order_id}/supplies", response_model=SalesOrderView, name="link_supplies"
)
def put_supplies(
    sales_order_id: str, body: SuppliesBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        orders.set_supplies(s, auth.ctx, sales_order_id, body.orderIds, now=clock)
        return order_view(s, auth.ctx, sales_order_id, today=_today(clock))


@router.get("/procurement/orders", response_model=PlacedOrderList, name="list_purchase_orders")
def list_purchase_orders(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        placed = placed_orders(s, auth.ctx, _today(clock))
        return {"items": [placed_order_view(p) for p in placed.values()]}
