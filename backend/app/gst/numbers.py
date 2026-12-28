"""The GST number of a buyer or a vendor.

A number is kept only when its check character fits. What the register said about it stands beside
it with its day, and goes when the number changes.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.connections import cashfree
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import conflict, validation_failed
from app.platform.models import Buyer, Vendor
from app.rules.gstin import read_gstin
from app.settings import Settings


def _company(
    session: Session, ctx: WorkspaceContext, kind: str, company_id: str, *, lock: bool = False
) -> Buyer | Vendor:
    if kind == "buyer":
        buyers = scoped(session, ctx, Buyer, "buyer_id")
        return buyers.require(company_id, what="The buyer", for_update=lock)
    vendors = scoped(session, ctx, Vendor, "vendor_id")
    return vendors.require(company_id, what="The vendor", for_update=lock)


def keep_number(
    session: Session,
    ctx: WorkspaceContext,
    kind: str,
    company_id: str,
    text: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any] | None:
    """An empty text takes the number away."""
    number = read_gstin(text) if text.strip() else None
    if text.strip() and number is None:
        raise validation_failed(
            "gstNumber", "This is not a GST number. Check its 15 letters and digits."
        )
    company = _company(session, ctx, kind, company_id, lock=True)
    if company.gst_number != number:
        company.gst_number = number
        company.gst_status = company.gst_legal_name = company.gst_checked_at = None
        record(session, ctx, "gst-number-set", ref=(kind, company_id), now=now)
    return company.gst_view()


def check_number(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    company_id: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any] | None:
    with db.begin() as session:
        number = _company(session, ctx, kind, company_id).gst_number
    if number is None:
        raise conflict("no_gst_number", "Enter the GST number first.")
    answer = cashfree.ask(db, ctx, settings, number, now=now)
    with db.begin() as session:
        company = _company(session, ctx, kind, company_id, lock=True)
        if company.gst_number != number:
            raise conflict(
                "gst_number_changed", "The GST number was changed meanwhile. Check again."
            )
        company.gst_status, company.gst_legal_name = answer.status, answer.legal_name
        company.gst_checked_at = now()
        record(session, ctx, "gst-number-checked", ref=(kind, company_id), now=now)
        return company.gst_view()
