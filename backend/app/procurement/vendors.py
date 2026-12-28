"""What the workspace's own records say about its vendors: deliveries and price changes.

Facts and counts from quotations, orders and receipts people entered here. There is deliberately no
score, ranking or prediction. The number of queries does not grow with the number of vendors.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import Purchase, PurchaseOrder, Quotation, Vendor
from app.procurement.delivery import Delivery, tally
from app.procurement.line_file import PricedLine
from app.procurement.order_check import check_order
from app.procurement.price_history import DatedQuote, ItemHistory, price_history
from app.procurement.receipts import order_delivery, receipts_by_order, timing_view
from app.procurement.stored import lines_by_owner, money, plain


@dataclass(frozen=True)
class _Records:
    quotations: dict[str, Quotation]
    orders: list[tuple[PurchaseOrder, Delivery]]  # newest first
    lines: dict[str, list[PricedLine]]


def _records(
    session: Session, ctx: WorkspaceContext, today: date, vendor_id: str | None = None
) -> _Records:
    """Live quotations and orders of one vendor, or of all; quotation lines only for one."""
    one = [Quotation.vendor_id == vendor_id] if vendor_id else []
    quotations = {
        q.quotation_id: q
        for q in scoped(session, ctx, Quotation, "quotation_id").list(
            Quotation.removed_at.is_(None), *one
        )
    }
    orders = scoped(session, ctx, PurchaseOrder, "order_id").list(
        PurchaseOrder.quotation_id.in_(quotations),
        PurchaseOrder.removed_at.is_(None),
        order_by=(PurchaseOrder.ordered_on.desc(), PurchaseOrder.order_id),
    )
    order_ids = [o.order_id for o in orders]
    lines = lines_by_owner(session, ctx, list(quotations) if vendor_id else [], order_ids)
    receipts = receipts_by_order(session, ctx, order_ids)
    return _Records(
        quotations,
        [
            (
                o,
                order_delivery(
                    o, quotations[o.quotation_id], lines[o.order_id], receipts[o.order_id], today
                ),
            )
            for o in orders
        ],
        lines,
    )


def _summary(vendor: Vendor, quotation_count: int, deliveries: list[Delivery]) -> dict[str, Any]:
    return {
        "vendorId": vendor.vendor_id,
        "name": vendor.name,
        "gst": vendor.gst_view(),
        "quotationCount": quotation_count,
        "orderCount": len(deliveries),
        "deliveries": tally(deliveries),
    }


def list_vendors(session: Session, ctx: WorkspaceContext, *, today: date) -> list[dict[str, Any]]:
    vendors = scoped(session, ctx, Vendor, "vendor_id").list(order_by=func.lower(Vendor.name))
    records = _records(session, ctx, today)
    quoted: dict[str, int] = defaultdict(int)
    delivered: dict[str, list[Delivery]] = defaultdict(list)
    for quotation in records.quotations.values():
        quoted[quotation.vendor_id] += 1
    for order, delivery in records.orders:
        delivered[records.quotations[order.quotation_id].vendor_id].append(delivery)
    return [_summary(v, quoted[v.vendor_id], delivered[v.vendor_id]) for v in vendors]


def _order_row(
    order: PurchaseOrder, delivery: Delivery, records: _Records, titles: dict[str, str]
) -> dict[str, Any]:
    quotation = records.quotations[order.quotation_id]
    findings = check_order(
        records.lines[order.order_id],
        records.lines[order.quotation_id],
        order.ordered_on,
        quotation.valid_until,
    )
    return {
        "orderId": order.order_id,
        "purchaseId": quotation.purchase_id,
        "purchaseTitle": titles[quotation.purchase_id],
        "reference": order.reference,
        "orderedOn": order.ordered_on.isoformat(),
        **timing_view(delivery),
        "differences": len(findings),
    }


def _item_row(item: ItemHistory, quotations: dict[str, Quotation]) -> dict[str, Any]:
    return {
        "item": item.code,
        "prices": [
            {
                "quotationId": p.quotation_id,
                "purchaseId": quotations[p.quotation_id].purchase_id,
                "reference": quotations[p.quotation_id].reference,
                "quotedOn": p.quoted_on.isoformat(),
                "quantity": plain(p.line.quantity),
                "unit": p.line.unit,
                "unitPrice": money(p.line.unit_price),
                "change": money(p.change),
                "changePercent": str(p.change_percent) if p.change_percent is not None else None,
            }
            for p in item.points
        ],
    }


def vendor_view(
    session: Session, ctx: WorkspaceContext, vendor_id: str, *, today: date
) -> dict[str, Any]:
    vendor = scoped(session, ctx, Vendor, "vendor_id").require(vendor_id, what="The vendor")
    records = _records(session, ctx, today, vendor_id)
    quotations = records.quotations
    purchases = scoped(session, ctx, Purchase, "purchase_id").list(
        Purchase.purchase_id.in_({q.purchase_id for q in quotations.values()})
    )
    titles = {p.purchase_id: p.title for p in purchases}
    history = price_history(
        [
            DatedQuote(q.quotation_id, q.quoted_on, records.lines[q.quotation_id])
            for q in sorted(quotations.values(), key=lambda q: (q.added_at, q.quotation_id))
        ]
    )
    return {
        **_summary(vendor, len(quotations), [d for _, d in records.orders]),
        "orders": [_order_row(o, d, records, titles) for o, d in records.orders],
        "items": [_item_row(item, quotations) for item in history],
    }
