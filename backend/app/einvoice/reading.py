"""Find the signed code of an e-invoice in a stored document and set it beside the case.

Nothing is saved: the code is read each time a person asks, and a person decides what to do with it.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import zxingcpp
from sqlalchemy.orm import Session

from app.documents.service import original_reader
from app.documents.store import DocumentStore
from app.einvoice.signed_code import SignedCode, read_signed_code
from app.einvoice.trusted_keys import trusted_keys
from app.extraction.page_text import refused_in_words, render_page
from app.payments.invoice_values import invoice_totals_and_dates
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, validation_failed
from app.platform.models import Buyer, Case, Document
from app.platform.rate_limit import enforce
from app.rules.money import money_text

PAGES = 3  # the code stands on the first page, or on the last of a short invoice
READS_PER_HOUR = 120
QR = zxingcpp.BarcodeFormats(zxingcpp.BarcodeFormat.QRCode)


def _grey_picture(pnm: bytes) -> Any:
    """The picture ``pdftoppm -gray`` writes: ``P5 width height 255`` and then one byte a dot."""
    magic, width, height, deepest = pnm[:60].split(maxsplit=4)[:4]
    columns, rows = int(width), int(height)
    if (magic, deepest) != (b"P5", b"255") or len(pnm) < columns * rows:
        raise validation_failed("file", "This file could not be read.")
    # The dots are taken from the end: the first of them may look like one more space.
    return memoryview(pnm)[-columns * rows :].cast("B", (rows, columns))


def _codes(data: bytes, pages: int) -> list[str]:
    found = []
    with tempfile.TemporaryDirectory() as folder:  # the decrypted copy is removed right after
        pdf = Path(folder) / "invoice.pdf"
        pdf.write_bytes(data)
        for page in range(1, min(pages, PAGES) + 1):
            picture = _grey_picture(render_page(pdf, page, "-gray"))
            seen = zxingcpp.read_barcodes(picture, formats=QR)
            found += [code.text for code in seen]
    return found


def find_code(data: bytes, pages: int) -> SignedCode | None:
    with refused_in_words(PAGES):
        texts = _codes(data, pages)
    read = [code for text in texts if (code := read_signed_code(text, trusted_keys()))]
    genuine = [code for code in read if code.signature == "valid"]
    return next(iter(genuine or read), None)


def _check(key: str, on_code: str | None, in_case: str | None) -> dict[str, Any]:
    same = on_code.casefold() == in_case.casefold() if on_code and in_case else None
    return {"key": key, "onCode": on_code, "inCase": in_case, "same": same}


def _compared(
    session: Session, ctx: WorkspaceContext, case_id: str, code: SignedCode
) -> list[dict[str, Any]]:
    case = scoped(session, ctx, Case, "case_id").require(case_id, what="The case")
    buyer = scoped(session, ctx, Buyer, "buyer_id").require(case.buyer_id, what="The buyer")
    totals, dates = invoice_totals_and_dates(session, ctx, [case_id])
    day, here = code.invoice_date, dates.get(case_id)
    return [
        _check("invoice-number", code.invoice_number, case.invoice_number),
        _check(
            "invoice-date", day.isoformat() if day else None, here.isoformat() if here else None
        ),
        _check("invoice-total", money_text(code.total), money_text(totals.get(case_id))),
        _check("buyer-gst-number", code.buyer_gst_number, buyer.gst_number),
    ]


def read_document(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    document_id: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    enforce(db, f"einvoice:workspace:{ctx.workspace_id}", READS_PER_HOUR, 60 * 60, now)
    with db.begin() as session:
        doc = scoped(session, ctx, Document, "document_id").require(
            document_id, what="The document"
        )
        session.expunge(doc)
    if doc.mime_type != "application/pdf":
        raise validation_failed("file", "Only the PDF of an e-invoice can be read.")
    data = original_reader(store)(doc)
    if data is None:
        raise AppError("server_error", "The file could not be read.")
    code = find_code(data, doc.page_count)
    if code is None:
        return {"code": None, "checks": []}
    with db.begin() as session:
        checks = _compared(session, ctx, doc.case_id, code)
    return {
        "code": {
            "signature": code.signature,
            "irn": code.irn,
            "kind": code.kind,
            "sellerGstNumber": code.seller_gst_number,
            "lineCount": code.line_count,
        },
        "checks": checks,
    }
