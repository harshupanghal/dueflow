"""Purchase orders as another module sees them: what each still owes, and by when."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import PurchaseOrder, Quotation, Vendor
from app.procurement.delivery import Delivery
from app.procurement.line_file import PricedLine
from app.procurement.receipts import Receipt, order_delivery, receipts_by_order, timing_view
from app.procurement.stored import lines_by_owner


@dataclass(frozen=True)
class PlacedOrder:
    order: PurchaseOrder
    purchase_id: str
    vendor_name: str
    lines: list[PricedLine]
    receipts: list[Receipt]
    delivery: Delivery


def placed_orders(
    session: Session, ctx: WorkspaceContext, today: date, order_ids: Collection[str] | None = None
) -> dict[str, PlacedOrder]:
    """Live purchase orders by id, newest first: the ones asked for, or all."""
    chosen = [] if order_ids is None else [PurchaseOrder.order_id.in_(order_ids)]
    orders = scoped(session, ctx, PurchaseOrder, "order_id").list(
        PurchaseOrder.removed_at.is_(None),
        *chosen,
        order_by=(PurchaseOrder.ordered_on.desc(), PurchaseOrder.order_id),
    )
    ids = [o.order_id for o in orders]
    quotations = {
        q.quotation_id: q
        for q in scoped(session, ctx, Quotation, "quotation_id").list(
            Quotation.quotation_id.in_({o.quotation_id for o in orders})
        )
    }
    vendors = scoped(session, ctx, Vendor, "vendor_id").list(
        Vendor.vendor_id.in_({q.vendor_id for q in quotations.values()})
    )
    names = {v.vendor_id: v.name for v in vendors}
    lines = lines_by_owner(session, ctx, [], ids)
    receipts = receipts_by_order(session, ctx, ids)
    found = {}
    for o in orders:
        q = quotations[o.quotation_id]
        delivery = order_delivery(o, q, lines[o.order_id], receipts[o.order_id], today)
        found[o.order_id] = PlacedOrder(
            o, q.purchase_id, names[q.vendor_id], lines[o.order_id], receipts[o.order_id], delivery
        )
    return found


def placed_order_view(placed: PlacedOrder) -> dict[str, Any]:
    return {
        "orderId": placed.order.order_id,
        "purchaseId": placed.purchase_id,
        "vendorName": placed.vendor_name,
        "reference": placed.order.reference,
        "orderedOn": placed.order.ordered_on.isoformat(),
        **timing_view(placed.delivery),
    }
