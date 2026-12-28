"""Routes that read from the connected Zoho Books company. Anyone in the workspace may use them;
only an Owner connects the account (``app/connections/router.py``)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Request

from app.fulfilment.schemas import TallyDraft
from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep
from app.imports import zoho
from app.imports.schemas import (
    CaseAdded,
    CompaniesAdded,
    CompaniesBody,
    InvoiceCaseBody,
    OrdersBody,
    OutsideCompanies,
    OutsideInvoices,
    OutsideOrders,
    StockAdded,
)

router = APIRouter(prefix="/connections/zoho")
Kind = Literal["customer", "vendor"]


@router.get("/orders", response_model=OutsideOrders, name="list_zoho_orders")
def list_orders(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    return zoho.orders(db, auth.ctx, settings, now=clock)


@router.post("/orders/drafts", response_model=TallyDraft, name="read_zoho_orders")
def read_orders(
    body: OrdersBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    return zoho.chosen_orders(db, auth.ctx, settings, body.orderIds, now=clock)


@router.post("/stock", status_code=201, response_model=StockAdded, name="import_zoho_stock")
def import_stock(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    return zoho.stock(db, auth.ctx, settings, now=clock)


@router.get("/companies/{kind}", response_model=OutsideCompanies, name="list_zoho_companies")
def list_companies(
    kind: Kind, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    return zoho.companies(db, auth.ctx, settings, kind, now=clock)


@router.post(
    "/companies/{kind}", status_code=201, response_model=CompaniesAdded, name="add_zoho_companies"
)
def add_companies(
    kind: Kind,
    body: CompaniesBody,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    return zoho.add_companies(db, auth.ctx, settings, kind, body.contactIds, now=clock)


@router.get("/invoices", response_model=OutsideInvoices, name="list_zoho_invoices")
def list_invoices(
    auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    return zoho.invoices(db, auth.ctx, settings, now=clock)


@router.post(
    "/invoices/{invoice_id}/case",
    status_code=201,
    response_model=CaseAdded,
    name="add_zoho_invoice_case",
)
def add_invoice_case(
    invoice_id: str,
    body: InvoiceCaseBody,
    request: Request,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    return zoho.invoice_case(
        db, request.app.state.store, auth.ctx, settings, invoice_id, body.buyerId,
        body.poReference, now=clock,
    )  # fmt: skip
