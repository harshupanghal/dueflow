"""Procurement routes: purchases, the quotations compared in each, and orders checked against them."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.procurement import drafts, purchases, quotations, receipts, vendors
from app.procurement.schemas import (
    LineDraft,
    PurchaseList,
    PurchaseSummary,
    PurchaseView,
    VendorList,
    VendorView,
)
from app.procurement.view import purchase_view
from app.rules.dates import india_today

router = APIRouter()

Text = Annotated[str, Form(max_length=500)]  # the service sets each field's own limit
Upload = Annotated[UploadFile, File()]


class PurchaseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(max_length=500)


class ReceivedLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item: str = Field(max_length=60)
    quantity: str = Field(max_length=40)  # plain digits, at most 3 decimal places


class ReceiptBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receivedOn: str = Field(max_length=40)  # noqa: N815 - from the order date up to today
    reference: str | None = Field(default=None, max_length=500)  # the service allows 60
    lines: list[ReceivedLine] = Field(max_length=200)


def _today(clock: ClockDep) -> date:
    return india_today(clock())


@router.get("/procurement/purchases", response_model=PurchaseList, name="list_purchases")
def list_purchases(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": purchases.list_purchases(s, auth.ctx)}


@router.post(
    "/procurement/purchases",
    status_code=201,
    response_model=PurchaseSummary,
    name="create_purchase",
)
def create_purchase(body: PurchaseBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return purchases.create_purchase(s, auth.ctx, body.title, now=clock)


@router.get("/procurement/vendors", response_model=VendorList, name="list_vendors")
def list_vendors(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": vendors.list_vendors(s, auth.ctx, today=_today(clock))}


@router.get("/procurement/vendors/{vendor_id}", response_model=VendorView, name="get_vendor")
def get_vendor(vendor_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return vendors.vendor_view(s, auth.ctx, vendor_id, today=_today(clock))


@router.get(
    "/procurement/purchases/{purchase_id}", response_model=PurchaseView, name="get_purchase"
)
def get_purchase(purchase_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.post(
    "/procurement/line-drafts",
    response_model=LineDraft,
    name="read_line_draft",
    max_body_size=ONE_FILE,
)
def read_line_draft(auth: Authed, file: Upload) -> dict[str, Any]:
    return drafts.read_draft(file.filename or "", file_bytes(file))


@router.post(
    "/procurement/purchases/{purchase_id}/quotations",
    status_code=201,
    response_model=PurchaseView,
    name="add_quotation",
    max_body_size=ONE_FILE,
)
def add_quotation(
    purchase_id: str,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    vendorName: Text,  # noqa: N803 - contract field name
    reference: Text,
    quotedOn: Text,  # noqa: N803
    validUntil: Text = "",  # noqa: N803
    deliveryDays: Text = "",  # noqa: N803
    freight: Text = "",
) -> dict[str, Any]:
    data = file_bytes(file)
    with db.begin() as s:
        quotations.add_quotation(
            s, auth.ctx, purchase_id, filename=file.filename or "", data=data,
            vendor_name=vendorName, reference=reference, quoted_on=quotedOn,
            valid_until=validUntil, delivery_days=deliveryDays, freight=freight, now=clock,
        )  # fmt: skip
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.delete(
    "/procurement/quotations/{quotation_id}", response_model=PurchaseView, name="remove_quotation"
)
def remove_quotation(quotation_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        purchase_id = quotations.remove_quotation(s, auth.ctx, quotation_id, now=clock)
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.post(
    "/procurement/quotations/{quotation_id}/orders",
    status_code=201,
    response_model=PurchaseView,
    name="check_purchase_order",
    max_body_size=ONE_FILE,
)
def check_purchase_order(
    quotation_id: str,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    reference: Text,
    orderedOn: Text,  # noqa: N803 - contract field name
) -> dict[str, Any]:
    data = file_bytes(file)
    with db.begin() as s:
        purchase_id = quotations.add_order(
            s, auth.ctx, quotation_id, filename=file.filename or "", data=data,
            reference=reference, ordered_on=orderedOn, now=clock,
        )  # fmt: skip
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.delete(
    "/procurement/orders/{order_id}", response_model=PurchaseView, name="remove_purchase_order"
)
def remove_purchase_order(
    order_id: str, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        purchase_id = quotations.remove_order(s, auth.ctx, order_id, now=clock)
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.post(
    "/procurement/orders/{order_id}/receipts",
    status_code=201,
    response_model=PurchaseView,
    name="record_receipt",
)
def record_receipt(
    order_id: str, body: ReceiptBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        purchase_id = receipts.record_receipt(
            s, auth.ctx, order_id, received_on=body.receivedOn, reference=body.reference,
            quantities=[(line.item, line.quantity) for line in body.lines], now=clock,
        )  # fmt: skip
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.delete(
    "/procurement/receipts/{receipt_id}", response_model=PurchaseView, name="remove_receipt"
)
def remove_receipt(receipt_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        purchase_id = receipts.remove_receipt(s, auth.ctx, receipt_id, now=clock)
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))
