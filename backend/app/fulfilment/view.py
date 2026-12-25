"""Customer orders as the screens show them. Everything derived is worked out on every read."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.fulfilment.attention import (
    MILESTONES,
    Attention,
    Milestone,
    list_settled_on,
    reading_order,
)
from app.fulfilment.records import Materials, OrderRecord, load_workspace
from app.fulfilment.stored import Dispatch
from app.platform.authz import is_allowed
from app.platform.context import WorkspaceContext
from app.platform.errors import not_found
from app.platform.models import Case, SalesOrder
from app.procurement.line_file import item_key
from app.procurement.stored import plain
from app.procurement.supply import placed_order_view


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _attention_view(attention: Attention, names: dict[str, str]) -> dict[str, Any]:
    return {
        "state": attention.state,
        "reasons": [
            {
                "kind": r.kind,
                "subject": names.get(r.subject or "", r.subject)
                if r.kind == "material-short"
                else r.subject,
                "days": r.days,
                "quantity": plain(r.quantity),
            }
            for r in attention.reasons
        ],
        "unknowns": attention.unknowns,
    }


def _summary(r: OrderRecord) -> dict[str, Any]:
    # A material reason carries the item key; show the code as the material list writes it.
    names = {item_key(m.code): m.code for m in r.materials.lines} if r.materials else {}
    done = sum(r.dispatched.received[item_key(line.code)] >= line.quantity for line in r.lines)
    return {
        "salesOrderId": r.order.sales_order_id,
        "buyerId": r.order.buyer_id,
        "buyerName": r.buyer_name,
        "reference": r.order.reference,
        "orderedOn": r.order.ordered_on.isoformat(),
        "dueOn": _iso(r.order.due_on),
        "assignee": {"userId": r.assignee.user_id, "email": r.assignee.email}
        if r.assignee
        else None,
        "itemCount": len(r.lines),
        "itemsDispatched": done,
        "deliveredOn": _iso(r.delivered.completed_on),
        **_attention_view(r.attention, names),
    }


def list_orders(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    orders = load_workspace(session, ctx, today).orders
    records = sorted(orders, key=lambda r: reading_order(r.attention))
    return {"today": today.isoformat(), "items": [_summary(r) for r in records]}


def _milestone_view(kind: str, step: Milestone | None) -> dict[str, Any]:
    return {
        "kind": kind,
        "dueOn": _iso(step.due_on) if step else None,
        "doneOn": _iso(step.done_on) if step else None,
    }


def _line_views(r: OrderRecord) -> list[dict[str, Any]]:
    views = []
    for line in r.lines:
        key = item_key(line.code)
        sent = r.dispatched.received[key]
        views.append(
            {
                "item": line.code,
                "description": line.description,
                "unit": line.unit,
                "ordered": plain(line.quantity),
                "dispatched": plain(sent),
                "delivered": plain(r.delivered.received[key]),
                "outstanding": plain(line.quantity - sent),
                "fileRow": line.file_row,
                "source": line.raw_row,
            }
        )
    return views


def _dispatch_view(d: Dispatch, r: OrderRecord) -> dict[str, Any]:
    return {
        "dispatchId": d.row.dispatch_id,
        "dispatchedOn": d.row.dispatched_on.isoformat(),
        "reference": d.row.reference,
        "deliveredOn": _iso(d.row.delivered_on),
        "proofReference": d.row.proof_reference,
        "lines": [
            {"item": line.code, "quantity": plain(d.quantities[item_key(line.code)])}
            for line in r.lines
            if item_key(line.code) in d.quantities
        ],
    }


def _materials_view(
    materials: Materials | None, steps: Iterable[Milestone]
) -> dict[str, Any] | None:
    if materials is None:
        return None
    as_of = materials.source.as_of
    return {
        "asOf": as_of.isoformat(),
        "settledOn": _iso(list_settled_on(steps, as_of)),
        "fileName": materials.source.original_name,
        "items": [
            {
                "item": line.code,
                "description": line.description,
                "unit": line.unit,
                "needed": plain(line.needed),
                "available": plain(found.available),
                "counted": plain(found.counted),
                "shared": found.shared,
                "arrived": plain(found.arrived),
                "coming": plain(found.coming),
                "short": plain(found.short),
                "status": found.status,
                "fileRow": line.file_row,
            }
            for line, found in zip(materials.lines, materials.readiness, strict=True)
        ],
    }


def _invoice_cases(
    session: Session, ctx: WorkspaceContext, order: SalesOrder
) -> list[dict[str, Any]]:
    """Invoice cases for the same buyer and purchase-order number."""
    cases = session.execute(
        select(Case)
        .where(
            Case.workspace_id == ctx.workspace_id,
            Case.buyer_id == order.buyer_id,
            func.lower(Case.po_reference) == func.lower(order.reference),
            Case.deletion_status == "none",
        )
        .order_by(Case.created_at)
    ).scalars()
    return [
        {
            "caseId": c.case_id,
            "caseNumber": c.case_number,
            "invoiceNumber": c.invoice_number,
            "state": c.state,
        }
        for c in cases
    ]


def order_view(
    session: Session, ctx: WorkspaceContext, sales_order_id: str, *, today: date
) -> dict[str, Any]:
    orders = load_workspace(session, ctx, today).orders
    r = next((o for o in orders if o.id == sales_order_id), None)
    if r is None:
        raise not_found("The order")
    return {
        **_summary(r),
        "today": today.isoformat(),
        "fileName": r.order.original_name,
        "lines": _line_views(r),
        "milestones": [_milestone_view(kind, r.milestones.get(kind)) for kind in MILESTONES],
        "dispatches": [_dispatch_view(d, r) for d in r.dispatches],
        "materials": _materials_view(r.materials, r.milestones.values()),
        "supplies": [placed_order_view(s) for s in r.supplies],
        "cases": _invoice_cases(session, ctx, r.order),
        "allowedActions": ["assign-others"] if is_allowed(ctx, "manage-users") else [],
    }
