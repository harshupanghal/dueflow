"""Record or remove goods received against a purchase order, and show how delivery stands.

A person types what arrived; nothing is assumed or proposed, and more than was ordered is accepted
and shown as such. The order row is locked first, so a receipt cannot be added to an order that is
being removed. A removed receipt is kept with who and when.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, not_found, validation_failed
from app.platform.models import (
    OrderReceipt,
    OrderReceiptLine,
    ProcurementLine,
    PurchaseOrder,
    Quotation,
)
from app.procurement.delivery import Delivery, Received, delivery_of
from app.procurement.line_file import PricedLine, item_key
from app.procurement.purchases import clean_text
from app.procurement.stored import plain
from app.rules.dates import india_today, parse_date
from app.rules.quantity import QuantityError, parse_quantity


@dataclass(frozen=True)
class Receipt:
    receipt_id: str
    received_on: date
    reference: str | None
    quantities: dict[str, Decimal]  # by item key


def receipts_by_order(
    session: Session, ctx: WorkspaceContext, order_ids: Sequence[str]
) -> dict[str, list[Receipt]]:
    """Live receipts of each order, oldest first."""
    rows = scoped(session, ctx, OrderReceipt, "receipt_id").list(
        OrderReceipt.order_id.in_(order_ids),
        OrderReceipt.removed_at.is_(None),
        order_by=(OrderReceipt.received_on, OrderReceipt.added_at),
    )
    lines = session.execute(
        select(OrderReceiptLine.receipt_id, ProcurementLine.code, OrderReceiptLine.quantity)
        .join(ProcurementLine, ProcurementLine.line_id == OrderReceiptLine.line_id)
        .where(
            OrderReceiptLine.workspace_id == ctx.workspace_id,
            OrderReceiptLine.receipt_id.in_([r.receipt_id for r in rows]),
        )
    )
    quantities: dict[str, dict[str, Decimal]] = defaultdict(dict)
    for receipt_id, code, quantity in lines:
        quantities[receipt_id][item_key(code)] = quantity
    found: dict[str, list[Receipt]] = defaultdict(list)
    for r in rows:
        found[r.order_id].append(
            Receipt(r.receipt_id, r.received_on, r.reference, quantities[r.receipt_id])
        )
    return found


def order_delivery(
    order: PurchaseOrder,
    quotation: Quotation,
    ordered: Sequence[PricedLine],
    receipts: Sequence[Receipt],
    today: date,
) -> Delivery:
    return delivery_of(
        {line.key: line.quantity for line in ordered},
        order.ordered_on,
        quotation.delivery_days,
        [Received(r.received_on, r.quantities) for r in receipts],
        today,
    )


def timing_view(delivery: Delivery) -> dict[str, Any]:
    expected, completed = delivery.expected_on, delivery.completed_on
    return {
        "status": delivery.status,
        "timing": delivery.timing,
        "expectedOn": expected.isoformat() if expected else None,
        "completedOn": completed.isoformat() if completed else None,
        "daysLate": delivery.days_late,
    }


def delivery_view(
    delivery: Delivery, ordered: Sequence[PricedLine], receipts: Sequence[Receipt]
) -> dict[str, Any]:
    return {
        **timing_view(delivery),
        "items": [
            {
                "item": line.code,
                "unit": line.unit,
                "ordered": plain(line.quantity),
                "received": plain(delivery.received[line.key]),
                "outstanding": plain(line.quantity - delivery.received[line.key]),
            }
            for line in ordered
        ],
        "receipts": [
            {
                "receiptId": r.receipt_id,
                "receivedOn": r.received_on.isoformat(),
                "reference": r.reference,
                "lines": [
                    {"item": line.code, "quantity": plain(r.quantities[line.key])}
                    for line in ordered
                    if line.key in r.quantities
                ],
            }
            for r in receipts
        ],
    }


def _received_lines(
    order_lines: Sequence[ProcurementLine], quantities: Sequence[tuple[str, str]]
) -> dict[str, tuple[str, Decimal]]:
    """The order line and quantity received, by item key."""
    line_ids = {item_key(line.code): line.line_id for line in order_lines}
    received: dict[str, tuple[str, Decimal]] = {}
    for item, text in quantities:
        key = item_key(item)
        if key not in line_ids or key in received:
            raise validation_failed("lines", "Name each received item once, as on the order.")
        try:
            quantity = parse_quantity(text.strip()).value
        except QuantityError:
            quantity = Decimal(0)
        if quantity <= 0:
            raise validation_failed("lines", f"Enter the quantity of {item} in digits above zero.")
        received[key] = (line_ids[key], quantity)
    if not received:
        raise validation_failed("lines", "Enter the quantity received of at least one item.")
    return received


def _purchase_of(session: Session, ctx: WorkspaceContext, order: PurchaseOrder) -> str:
    quotation = scoped(session, ctx, Quotation, "quotation_id").require(order.quotation_id)
    return quotation.purchase_id


def record_receipt(
    session: Session,
    ctx: WorkspaceContext,
    order_id: str,
    *,
    received_on: str,
    reference: str | None,
    quantities: Sequence[tuple[str, str]],
    now: Clock = utc_now,
) -> str:
    order = scoped(session, ctx, PurchaseOrder, "order_id").get(order_id, for_update=True)
    if order is None or order.removed_at is not None:
        raise not_found("The purchase order")
    day = parse_date(received_on, india_today(now()))
    if day is None or day < order.ordered_on:
        raise validation_failed("receivedOn", "Enter a date from the order date up to today.")
    ref_text = clean_text(reference, "reference", 60) if reference and reference.strip() else None
    order_lines = scoped(session, ctx, ProcurementLine, "line_id").list(
        ProcurementLine.order_id == order_id
    )
    received = _received_lines(order_lines, quantities)
    typed = {key: quantity for key, (_, quantity) in received.items()}
    if any(
        (r.received_on, r.reference, r.quantities) == (day, ref_text, typed)
        for r in receipts_by_order(session, ctx, [order_id])[order_id]
    ):
        raise conflict("duplicate", "The same delivery is already recorded on this order.")
    receipt = OrderReceipt(
        receipt_id=new_id(),
        workspace_id=ctx.workspace_id,
        order_id=order_id,
        received_on=day,
        reference=ref_text,
        added_by=ctx.user_id or "",
        added_at=now(),
    )
    session.add(receipt)
    session.flush()
    session.add_all(
        OrderReceiptLine(
            receipt_id=receipt.receipt_id,
            line_id=line_id,
            workspace_id=ctx.workspace_id,
            quantity=quantity,
        )
        for line_id, quantity in received.values()
    )
    session.flush()
    record(session, ctx, "receipt-recorded", ref=("order_receipt", receipt.receipt_id), now=now)
    return _purchase_of(session, ctx, order)


def remove_receipt(
    session: Session, ctx: WorkspaceContext, receipt_id: str, *, now: Clock = utc_now
) -> str:
    receipt = scoped(session, ctx, OrderReceipt, "receipt_id").get(receipt_id, for_update=True)
    if receipt is None or receipt.removed_at is not None:
        raise not_found("The delivery")
    receipt.removed_by = ctx.user_id
    receipt.removed_at = now()
    record(session, ctx, "receipt-removed", ref=("order_receipt", receipt_id), now=now)
    order = scoped(session, ctx, PurchaseOrder, "order_id").require(receipt.order_id)
    return _purchase_of(session, ctx, order)
