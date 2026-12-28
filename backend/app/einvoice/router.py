"""Route for the signed code of an e-invoice."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.einvoice import reading
from app.identity.deps import Authed, ClockDep, DbDep

router = APIRouter()


class EInvoiceCode(BaseModel):
    signature: Literal["valid", "broken", "unknown-key"]
    irn: str
    kind: Literal["invoice", "credit-note", "debit-note"] | None
    sellerGstNumber: str | None  # noqa: N815 - contract field names
    lineCount: int | None  # noqa: N815


class EInvoiceCheck(BaseModel):
    key: Literal["invoice-number", "invoice-date", "invoice-total", "buyer-gst-number"]
    onCode: str | None  # noqa: N815
    inCase: str | None  # noqa: N815 - a total only once a person confirmed it
    same: bool | None  # None: one of the two is not known


class EInvoiceReading(BaseModel):
    code: EInvoiceCode | None  # None: the document has no such code
    checks: list[EInvoiceCheck]


@router.get(
    "/documents/{document_id}/e-invoice", response_model=EInvoiceReading, name="read_e_invoice"
)
def read_e_invoice(
    document_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    store = request.app.state.store
    return reading.read_document(db, store, auth.ctx, document_id, now=clock)
