"""Zoho Books to DueFlow. A person sees what is there and chooses; every record chosen is read again
from Zoho, so what is added never comes from the browser."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.case import directory
from app.connections.zoho import record_id, zoho_books
from app.documents import pdf_check
from app.documents.csv_table import LineFileError
from app.documents.service import upload
from app.documents.store import DocumentStore
from app.fulfilment.tally_draft import order_drafts
from app.gst.numbers import keep_number
from app.identity.security import is_valid_email, normalise_email
from app.imports import zoho_records as records
from app.inventory.imports import import_stock
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, conflict, validation_failed
from app.platform.models import Buyer, Case, Vendor
from app.procurement.line_file import item_key
from app.procurement.purchases import vendor_named
from app.rules.dates import india_today
from app.rules.gstin import read_gstin
from app.settings import Settings

ITEM_PAGES = 25  # 5,000 items, the most a stock count holds
COMPANY_PAGES = 5
NEWEST = {"sort_column": "date", "sort_order": "D"}


def _iso(found: date | None) -> str | None:
    return found.isoformat() if found else None


def _real(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in rows if records.words(r, "status") not in records.NOT_YET_REAL]


def orders(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> dict[str, Any]:
    """The newest sales orders, without their lines: Zoho gives those one order at a time."""
    with zoho_books(db, ctx, settings, now=now) as books:
        rows, more = books.page("/salesorders", "salesorders", 1, **NEWEST)
    found = [
        {
            "orderId": records.words(r, "salesorder_id"),
            "party": records.words(r, "customer_name"),
            "reference": records.words(r, "reference_number", "salesorder_number"),
            "orderedOn": _iso(records.day(r, "date")),
            "status": records.words(r, "status").replace("_", " "),
        }
        for r in _real(rows)
    ]
    return {"orders": found, "more": more}


def chosen_orders(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    order_ids: Sequence[str],
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    ids = [record_id(i, "orderIds") for i in dict.fromkeys(order_ids)]
    with zoho_books(db, ctx, settings, now=now) as books:
        found = [records.order(books.get(f"/salesorders/{i}", "salesorder")) for i in ids]
    with db.begin() as session:
        drafts = order_drafts(session, ctx, found, today=india_today(now()))
    return {"fileName": "Zoho Books", "orders": drafts}


def stock(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> dict[str, Any]:
    """Stock on hand as a new count, true today."""
    with zoho_books(db, ctx, settings, now=now) as books:
        rows, more = books.rows("/items", "items", ITEM_PAGES, filter_by="Status.Active")
    if more:
        raise validation_failed("items", "Zoho Books has more than 5,000 items.")
    try:
        data, left_out = records.stock_file(rows)
    except LineFileError as exc:
        raise validation_failed("items", str(exc)) from exc
    with db.begin() as session:
        import_stock(
            session, ctx, filename="Zoho Books", data=data,
            as_of=india_today(now()).isoformat(), now=now,
        )  # fmt: skip
    return {"items": len(rows) - left_out, "leftOut": left_out}


def _names(session: Session, ctx: WorkspaceContext, kind: str) -> set[str]:
    if kind == "customer":
        return {item_key(b.name) for b in scoped(session, ctx, Buyer, "buyer_id").list()}
    return {item_key(v.name) for v in scoped(session, ctx, Vendor, "vendor_id").list()}


def companies(
    db: Database, ctx: WorkspaceContext, settings: Settings, kind: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    """Customers (buyers here) or vendors (suppliers here)."""
    with zoho_books(db, ctx, settings, now=now) as books:
        rows, more = books.rows(
            "/contacts", "contacts", COMPANY_PAGES, filter_by="Status.Active", contact_type=kind
        )
    with db.begin() as session:
        here = _names(session, ctx, kind)
    found = []
    for row in rows:
        company = records.company(row)
        if records.words(row, "contact_type") == kind and company.name:
            found.append(
                {
                    "contactId": records.words(row, "contact_id"),
                    "name": company.name,
                    "email": company.email or None,
                    "alreadyAdded": item_key(company.name) in here,
                }
            )
    return {"companies": found, "more": more}


def _add_buyer(session: Session, ctx: WorkspaceContext, found: records.Company, now: Clock) -> str:
    buyer = directory.create_buyer(session, ctx, found.name, now=now)
    if is_valid_email(normalise_email(found.email)):
        directory.add_contact(
            session, ctx, buyer["buyerId"], found.contact_name[:160], found.email, now=now
        )
    return str(buyer["buyerId"])


def add_companies(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    contact_ids: Sequence[str],
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    ids = [record_id(i, "contactIds") for i in dict.fromkeys(contact_ids)]
    with zoho_books(db, ctx, settings, now=now) as books:
        found = [records.company(books.get(f"/contacts/{i}", "contact")) for i in ids]
    added, skipped = 0, []
    with db.begin() as session:
        here = _names(session, ctx, kind)
        for company in found:
            if item_key(company.name) in here or not 1 <= len(company.name) <= 160:
                skipped.append(company.name[:160])
                continue
            if kind == "customer":
                which, company_id = "buyer", _add_buyer(session, ctx, company, now)
            else:
                which, company_id = "vendor", vendor_named(session, ctx, company.name, now)
            if read_gstin(company.gst_number):  # one that cannot be right is left out
                keep_number(session, ctx, which, company_id, company.gst_number, now=now)
            here.add(item_key(company.name))
            added += 1
    return {"added": added, "skipped": skipped}


def invoices(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> dict[str, Any]:
    with zoho_books(db, ctx, settings, now=now) as books:
        rows, more = books.page("/invoices", "invoices", 1, **NEWEST)
    with db.begin() as session:
        buyers = {
            item_key(b.name): b.buyer_id for b in scoped(session, ctx, Buyer, "buyer_id").list()
        }
        here = {
            (c.buyer_id, item_key(c.invoice_number))
            for c in scoped(session, ctx, Case, "case_id").list(Case.invoice_number.is_not(None))
            if c.invoice_number
        }
    found = []
    for row in _real(rows):
        party, invoice = records.words(row, "customer_name"), records.words(row, "invoice_number")
        buyer_id, total = buyers.get(item_key(party)), records.number(row.get("total"))
        found.append(
            {
                "invoiceId": records.words(row, "invoice_id"),
                "invoiceNumber": invoice,
                "party": party,
                "buyerId": buyer_id,
                "poReference": records.words(row, "reference_number"),
                "date": _iso(records.day(row, "date")),
                "total": f"{total:.2f}" if total is not None else None,
                "currency": records.words(row, "currency_code") or "INR",
                "alreadyAdded": (buyer_id, item_key(invoice)) in here,
            }
        )
    return {"invoices": found, "more": more}


def invoice_case(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    settings: Settings,
    invoice_id: str,
    buyer_id: str,
    po_reference: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    """A new case with the invoice's own PDF in it. Its values are read and confirmed as always."""
    record_id(invoice_id, "invoiceId")
    with zoho_books(db, ctx, settings, now=now) as books:
        found = books.get(f"/invoices/{invoice_id}", "invoice")
        pdf = books.invoice_pdf(invoice_id)
    invoice = records.words(found, "invoice_number")
    if not invoice or not pdf_check.check_file(pdf).ok:
        raise AppError("conflict", "Zoho Books did not send a readable invoice.",
                       {"reason": "connection_failed"})  # fmt: skip
    with db.begin() as session:
        taken = session.execute(
            select(Case.case_number).where(
                Case.workspace_id == ctx.workspace_id,
                Case.buyer_id == buyer_id,
                func.lower(Case.invoice_number) == invoice.lower(),
            )
        ).scalar()
        if taken is not None:
            raise conflict("duplicate", f"Invoice {invoice} is already in case {taken}.")
        case_id = directory.create_case(
            session, ctx, buyer_id, po_reference, invoice, now=now
        ).case_id
    upload(db, store, ctx, case_id, [(f"{invoice}.pdf", pdf)], "invoice", now=now)
    return {"caseId": case_id}
