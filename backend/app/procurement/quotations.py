"""Add or remove a supplier quotation, or a purchase order placed on one.

The terms are typed by a person and the lines come from the uploaded CSV; nothing is read by AI and
nothing is sent to a vendor. The purchase row is locked first, so two uploads cannot both become the
same vendor's quotation, and an order cannot be added to a quotation that is being removed.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.documents.csv_table import LineFileError
from app.documents.service import clean_name
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, not_found, validation_failed
from app.platform.models import OrderReceipt, ProcurementLine, Purchase, PurchaseOrder, Quotation
from app.procurement.line_file import PricedLine, read_lines
from app.procurement.purchases import clean_text, vendor_named
from app.rules.dates import india_today, parse_date
from app.rules.money import parse_amount

MAX_QUOTATIONS = 10
MAX_DELIVERY_DAYS = 730


def live_quotations(session: Session, ctx: WorkspaceContext, purchase_id: str) -> list[Quotation]:
    return scoped(session, ctx, Quotation, "quotation_id").list(
        Quotation.purchase_id == purchase_id,
        Quotation.removed_at.is_(None),
        order_by=(Quotation.added_at, Quotation.quotation_id),
    )


def _read(data: bytes) -> list[PricedLine]:
    try:
        return read_lines(data)
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc


def _past_date(text: str, field: str, now: Clock) -> date:
    day = parse_date(text, india_today(now()))
    if day is None:
        raise validation_failed(field, "Enter a date that is not in the future.")
    return day


def _add_lines(
    session: Session, ctx: WorkspaceContext, lines: Sequence[PricedLine], **owner: str
) -> None:
    session.add_all(
        ProcurementLine(
            line_id=new_id(),
            workspace_id=ctx.workspace_id,
            file_row=line.row,
            code=line.code,
            description=line.description,
            unit=line.unit,
            quantity=line.quantity,
            unit_price=line.unit_price,
            tax_rate=line.tax_rate,
            raw_row=line.raw_row,
            **owner,
        )
        for line in lines
    )
    session.flush()


def _optional_terms(quoted_on: date, valid_until: str, days: str, freight: str) -> dict[str, Any]:
    """Terms a quotation may leave out; blank means not stated, which is not the same as zero."""
    until = parse_date(valid_until) if valid_until else None
    if valid_until and (until is None or until < quoted_on):
        raise validation_failed("validUntil", "Enter a date on or after the quotation date.")
    if days and (not re.fullmatch(r"[0-9]{1,3}", days) or int(days) > MAX_DELIVERY_DAYS):
        raise validation_failed("deliveryDays", f"Enter whole days, up to {MAX_DELIVERY_DAYS}.")
    charge = parse_amount(freight, allow_zero=True) if freight else None
    if freight and charge is None:
        raise validation_failed("freight", "Enter the amount in digits, for example 1180.50.")
    return {
        "valid_until": until,
        "delivery_days": int(days) if days else None,
        "freight": charge,
    }


def add_quotation(
    session: Session,
    ctx: WorkspaceContext,
    purchase_id: str,
    *,
    filename: str,
    data: bytes,
    vendor_name: str,
    reference: str,
    quoted_on: str,
    valid_until: str = "",
    delivery_days: str = "",
    freight: str = "",
    now: Clock = utc_now,
) -> None:
    ref_text = clean_text(reference, "reference", 60)
    day = _past_date(quoted_on, "quotedOn", now)
    terms = _optional_terms(day, valid_until.strip(), delivery_days.strip(), freight.strip())
    lines = _read(data)
    content_hash = hashlib.sha256(data).hexdigest()

    purchases = scoped(session, ctx, Purchase, "purchase_id")
    purchases.require(purchase_id, for_update=True, what="The purchase")
    live = live_quotations(session, ctx, purchase_id)
    if len(live) >= MAX_QUOTATIONS:
        raise conflict("too_many", f"A purchase can compare up to {MAX_QUOTATIONS} quotations.")
    if any(q.content_hash == content_hash for q in live):
        raise conflict("duplicate", "This file is already added to this purchase.")
    vendor_id = vendor_named(session, ctx, vendor_name, now)
    if any(q.vendor_id == vendor_id for q in live):
        raise conflict(
            "vendor_quoted",
            "This vendor already has a quotation here. Remove it first to add a revised one.",
        )
    quotation = Quotation(
        quotation_id=new_id(),
        workspace_id=ctx.workspace_id,
        purchase_id=purchase_id,
        vendor_id=vendor_id,
        reference=ref_text,
        quoted_on=day,
        original_name=clean_name(filename),
        content_hash=content_hash,
        added_by=ctx.user_id or "",
        added_at=now(),
        **terms,
    )
    session.add(quotation)
    session.flush()
    _add_lines(session, ctx, lines, quotation_id=quotation.quotation_id)
    record(session, ctx, "quotation-added", ref=("quotation", quotation.quotation_id), now=now)


def _live_quotation(session: Session, ctx: WorkspaceContext, quotation_id: str) -> Quotation:
    """The quotation, with its purchase locked before it is read as still live."""
    quotations = scoped(session, ctx, Quotation, "quotation_id")
    purchase_id = quotations.require(quotation_id, what="The quotation").purchase_id
    scoped(session, ctx, Purchase, "purchase_id").require(purchase_id, for_update=True)
    quotation = quotations.require(quotation_id, what="The quotation")
    session.refresh(quotation)
    if quotation.removed_at is not None:
        raise not_found("The quotation")
    return quotation


def remove_quotation(
    session: Session, ctx: WorkspaceContext, quotation_id: str, *, now: Clock = utc_now
) -> str:
    quotation = _live_quotation(session, ctx, quotation_id)
    if scoped(session, ctx, PurchaseOrder, "order_id").list(
        PurchaseOrder.quotation_id == quotation_id, PurchaseOrder.removed_at.is_(None), limit=1
    ):
        raise conflict("has_order", "A purchase order is checked against it. Remove that first.")
    quotation.removed_by = ctx.user_id
    quotation.removed_at = now()
    record(session, ctx, "quotation-removed", ref=("quotation", quotation_id), now=now)
    return quotation.purchase_id


def add_order(
    session: Session,
    ctx: WorkspaceContext,
    quotation_id: str,
    *,
    filename: str,
    data: bytes,
    reference: str,
    ordered_on: str,
    now: Clock = utc_now,
) -> str:
    ref_text = clean_text(reference, "reference", 60)
    day = _past_date(ordered_on, "orderedOn", now)
    lines = _read(data)
    quotation = _live_quotation(session, ctx, quotation_id)
    if scoped(session, ctx, PurchaseOrder, "order_id").list(
        func.lower(PurchaseOrder.reference) == func.lower(ref_text),
        PurchaseOrder.removed_at.is_(None),
        limit=1,
    ):
        raise conflict("duplicate", "A purchase order with this number is already added.")
    order = PurchaseOrder(
        order_id=new_id(),
        workspace_id=ctx.workspace_id,
        quotation_id=quotation_id,
        reference=ref_text,
        ordered_on=day,
        original_name=clean_name(filename),
        added_by=ctx.user_id or "",
        added_at=now(),
    )
    session.add(order)
    session.flush()
    _add_lines(session, ctx, lines, order_id=order.order_id)
    record(session, ctx, "order-checked", ref=("purchase_order", order.order_id), now=now)
    return quotation.purchase_id


def remove_order(
    session: Session, ctx: WorkspaceContext, order_id: str, *, now: Clock = utc_now
) -> str:
    order = scoped(session, ctx, PurchaseOrder, "order_id").get(order_id, for_update=True)
    if order is None or order.removed_at is not None:
        raise not_found("The purchase order")
    if scoped(session, ctx, OrderReceipt, "receipt_id").list(
        OrderReceipt.order_id == order_id, OrderReceipt.removed_at.is_(None), limit=1
    ):
        raise conflict("has_receipt", "Deliveries are recorded on it. Remove those first.")
    order.removed_by = ctx.user_id
    order.removed_at = now()
    record(session, ctx, "order-removed", ref=("purchase_order", order_id), now=now)
    quotation = scoped(session, ctx, Quotation, "quotation_id").require(order.quotation_id)
    return quotation.purchase_id
