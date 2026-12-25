"""Procurement routes: purchases, the quotations compared in each, and orders checked against them."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.documents.pdf_check import MAX_BYTES
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.errors import AppError
from app.procurement import purchases, quotations
from app.procurement.schemas import PurchaseList, PurchaseSummary, PurchaseView, VendorList
from app.procurement.view import purchase_view
from app.rules.dates import india_today

router = APIRouter()

Text = Annotated[str, Form(max_length=500)]  # the service sets each field's own limit
Upload = Annotated[UploadFile, File()]


class PurchaseBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(max_length=500)


def _bytes(file: UploadFile) -> bytes:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("payload_too_large", "The file is too large.")
    return data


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
def list_vendors(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": purchases.list_vendors(s, auth.ctx)}


@router.get(
    "/procurement/purchases/{purchase_id}", response_model=PurchaseView, name="get_purchase"
)
def get_purchase(purchase_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return purchase_view(s, auth.ctx, purchase_id, today=_today(clock))


@router.post(
    "/procurement/purchases/{purchase_id}/quotations",
    status_code=201,
    response_model=PurchaseView,
    name="add_quotation",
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
    data = _bytes(file)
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
    data = _bytes(file)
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
