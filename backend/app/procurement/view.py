"""One purchase as the screen shows it: quotations side by side and each order's differences.

Computed from the stored lines on every read, so nothing derived can go stale. Every figure names
the file row it came from.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import ProcurementLine, Purchase, PurchaseOrder, Quotation, Vendor
from app.procurement.compare import Comparison, Quote, Totals, compare
from app.procurement.line_file import PricedLine, item_key
from app.procurement.order_check import Finding, check_order
from app.procurement.quotations import live_quotations

_PRICE_KINDS = ("price-higher", "price-lower")


def plain(value: Decimal | None) -> str | None:
    """Plain digits without trailing zeros: 250.500 is shown as 250.5."""
    return format(value.normalize(), "f") if value is not None else None


def money(value: Decimal | None) -> str | None:
    """At least 2 decimals; a unit price keeps up to the 4 it was quoted with."""
    if value is None:
        return None
    return f"{value:.2f}" if value == round(value, 2) else plain(value)


def _priced(row: ProcurementLine) -> PricedLine:
    return PricedLine(
        code=row.code,
        description=row.description,
        unit=row.unit,
        quantity=row.quantity,
        unit_price=row.unit_price,
        tax_rate=row.tax_rate,
        row=row.file_row,
        raw_row=row.raw_row,
    )


def _lines_by_owner(
    session: Session, ctx: WorkspaceContext, quotation_ids: list[str], order_ids: list[str]
) -> dict[str, list[PricedLine]]:
    rows = scoped(session, ctx, ProcurementLine, "line_id").list(
        ProcurementLine.quotation_id.in_(quotation_ids) | ProcurementLine.order_id.in_(order_ids),
        order_by=ProcurementLine.file_row,
    )
    found: dict[str, list[PricedLine]] = defaultdict(list)
    for row in rows:
        found[row.quotation_id or row.order_id or ""].append(_priced(row))
    return found


def _quotation_view(q: Quotation, vendor: str, totals: Totals) -> dict[str, Any]:
    return {
        "quotationId": q.quotation_id,
        "vendorId": q.vendor_id,
        "vendorName": vendor,
        "reference": q.reference,
        "quotedOn": q.quoted_on.isoformat(),
        "validUntil": q.valid_until.isoformat() if q.valid_until else None,
        "deliveryDays": q.delivery_days,
        "fileName": q.original_name,
        "goods": money(totals.goods),
        "tax": money(totals.tax),
        "freight": money(q.freight),
        "total": money(totals.total),
        "unknowns": list(totals.unknowns),
        "missingItems": totals.missing_items,
        "expired": totals.expired,
        "lowest": totals.lowest,
    }


def _item_views(comparison: Comparison) -> list[dict[str, Any]]:
    return [
        {
            "item": row.code,
            "description": row.description,
            "issues": list(row.issues),
            "prices": [
                {
                    "quotationId": quotation_id,
                    "quantity": plain(cell.line.quantity),
                    "unit": cell.line.unit,
                    "unitPrice": money(cell.line.unit_price),
                    "taxRate": plain(cell.line.tax_rate),
                    "total": money(cell.total),
                    "lowest": cell.lowest,
                    "fileRow": cell.line.row,
                    "source": cell.line.raw_row,
                }
                for quotation_id, cell in row.cells.items()
            ],
        }
        for row in comparison.rows
    ]


def _value(kind: str, value: Decimal | str | None) -> str | None:
    if isinstance(value, Decimal):
        return money(value) if kind in _PRICE_KINDS else plain(value)
    return value


def _finding_view(
    finding: Finding, quote_rows: dict[str, int], order_rows: dict[str, int]
) -> dict[str, Any]:
    key = item_key(finding.item or "")
    return {
        "kind": finding.kind,
        "item": finding.item,
        "quoted": _value(finding.kind, finding.quoted),
        "ordered": _value(finding.kind, finding.ordered),
        "costDifference": money(finding.cost_difference),
        "quoteRow": quote_rows.get(key),
        "orderRow": order_rows.get(key),
    }


def _order_view(
    order: PurchaseOrder, quotation: Quotation, lines: dict[str, list[PricedLine]]
) -> dict[str, Any]:
    ordered = lines[order.order_id]
    quoted = lines[order.quotation_id]
    findings = check_order(ordered, quoted, order.ordered_on, quotation.valid_until)
    quote_rows = {line.key: line.row for line in quoted}
    order_rows = {line.key: line.row for line in ordered}
    return {
        "orderId": order.order_id,
        "quotationId": order.quotation_id,
        "reference": order.reference,
        "orderedOn": order.ordered_on.isoformat(),
        "fileName": order.original_name,
        "lineCount": len(ordered),
        "findings": [_finding_view(f, quote_rows, order_rows) for f in findings],
    }


def purchase_view(
    session: Session, ctx: WorkspaceContext, purchase_id: str, *, today: date
) -> dict[str, Any]:
    purchase = scoped(session, ctx, Purchase, "purchase_id").require(
        purchase_id, what="The purchase"
    )
    quotations = {q.quotation_id: q for q in live_quotations(session, ctx, purchase_id)}
    orders = scoped(session, ctx, PurchaseOrder, "order_id").list(
        PurchaseOrder.quotation_id.in_(quotations),
        PurchaseOrder.removed_at.is_(None),
        order_by=(PurchaseOrder.added_at, PurchaseOrder.order_id),
    )
    vendors = scoped(session, ctx, Vendor, "vendor_id").list(
        Vendor.vendor_id.in_([q.vendor_id for q in quotations.values()])
    )
    names = {v.vendor_id: v.name for v in vendors}
    lines = _lines_by_owner(session, ctx, list(quotations), [o.order_id for o in orders])
    comparison = compare(
        [Quote(qid, lines[qid], q.freight, q.valid_until) for qid, q in quotations.items()], today
    )
    return {
        "purchaseId": purchase.purchase_id,
        "title": purchase.title,
        "createdAt": purchase.created_at.isoformat(),
        "today": today.isoformat(),
        "quotations": [
            _quotation_view(q, names[q.vendor_id], comparison.totals[qid])
            for qid, q in quotations.items()
        ],
        "items": _item_views(comparison),
        "orders": [_order_view(o, quotations[o.quotation_id], lines) for o in orders],
    }
