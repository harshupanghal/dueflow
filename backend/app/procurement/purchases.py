"""Purchases and the vendors who quote for them: create, find and list."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import validation_failed
from app.platform.models import Purchase, PurchaseOrder, Quotation, Vendor


def clean_text(value: str, field: str, maximum: int) -> str:
    cleaned = " ".join(value.split())
    if not 1 <= len(cleaned) <= maximum or not cleaned.isprintable():
        raise validation_failed(field, f"Enter 1 to {maximum} characters.")
    return cleaned


def create_purchase(
    session: Session, ctx: WorkspaceContext, title: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    purchase = Purchase(
        purchase_id=new_id(),
        workspace_id=ctx.workspace_id,
        title=clean_text(title, "title", 160),
        created_by=ctx.user_id or "",
        created_at=now(),
    )
    session.add(purchase)
    session.flush()
    record(session, ctx, "purchase-created", ref=("purchase", purchase.purchase_id), now=now)
    return _summary(purchase, 0, 0)


def _summary(purchase: Purchase, quotations: int, orders: int) -> dict[str, Any]:
    return {
        "purchaseId": purchase.purchase_id,
        "title": purchase.title,
        "createdAt": purchase.created_at.isoformat(),
        "quotationCount": quotations,
        "orderCount": orders,
    }


def list_purchases(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    quotes = select(Quotation.purchase_id, func.count()).where(
        Quotation.workspace_id == ctx.workspace_id, Quotation.removed_at.is_(None)
    )
    orders = (
        select(Quotation.purchase_id, func.count())
        .join(PurchaseOrder, PurchaseOrder.quotation_id == Quotation.quotation_id)
        .where(PurchaseOrder.workspace_id == ctx.workspace_id, PurchaseOrder.removed_at.is_(None))
    )
    quoted = {p: n for p, n in session.execute(quotes.group_by(Quotation.purchase_id))}
    ordered = {p: n for p, n in session.execute(orders.group_by(Quotation.purchase_id))}
    purchases = scoped(session, ctx, Purchase, "purchase_id").list(
        order_by=(Purchase.created_at.desc(), Purchase.purchase_id)
    )
    return [
        _summary(p, quoted.get(p.purchase_id, 0), ordered.get(p.purchase_id, 0)) for p in purchases
    ]


def list_vendors(session: Session, ctx: WorkspaceContext) -> list[dict[str, str]]:
    vendors = scoped(session, ctx, Vendor, "vendor_id").list(order_by=func.lower(Vendor.name))
    return [{"vendorId": v.vendor_id, "name": v.name} for v in vendors]


def vendor_named(session: Session, ctx: WorkspaceContext, name: str, now: Clock) -> str:
    """The id of the vendor with this name (letter case does not matter), created when new."""
    name = clean_text(name, "vendorName", 160)
    created = session.execute(
        insert(Vendor)
        .values(vendor_id=new_id(), workspace_id=ctx.workspace_id, name=name)
        .on_conflict_do_nothing()
        .returning(Vendor.vendor_id)
    ).scalar_one_or_none()
    if created is not None:
        record(session, ctx, "vendor-created", ref=("vendor", created), now=now)
        return created
    return session.execute(
        select(Vendor.vendor_id).where(
            Vendor.workspace_id == ctx.workspace_id, func.lower(Vendor.name) == func.lower(name)
        )
    ).scalar_one()
