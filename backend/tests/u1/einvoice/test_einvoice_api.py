"""The code of an e-invoice beside the case it belongs to, through the API."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from sqlalchemy import text

from app.einvoice import reading
from tests.u1.einvoice.codes import pdf_with, token, trusted
from tests.u1.gst.numbers import BUYER, SELLER

pytestmark = pytest.mark.db


@pytest.fixture(autouse=True)
def our_key(monkeypatch):
    monkeypatch.setattr(reading, "trusted_keys", trusted)


def _document(client, data: bytes, name: str = "invoice.pdf") -> str:
    buyer = client.post("/v1/buyers", json={"name": "Kaveri"}).json()["buyerId"]
    body = {"buyerId": buyer, "poReference": "PO-1", "invoiceNumber": "inv-9"}
    case = client.post("/v1/cases", json=body).json()["caseId"]
    said = client.post(
        f"/v1/cases/{case}/documents",
        files=[("files", (name, data))],
        data={"documentType": "invoice"},
    )
    assert said.json()["refused"] == [], said.text
    client.put(f"/v1/gst-numbers/buyer/{buyer}", json={"gstNumber": SELLER})
    return str(said.json()["accepted"][0]["documentId"])


def test_the_code_is_found_and_set_beside_the_case(owner):
    document = _document(owner, pdf_with("upi://pay?pa=x@bank", token()))
    said = owner.get(f"/v1/documents/{document}/e-invoice")
    assert said.status_code == 200, said.text
    code = said.json()["code"]
    assert (code["signature"], code["sellerGstNumber"]) == ("valid", SELLER)
    checks = {c["key"]: (c["onCode"], c["inCase"], c["same"]) for c in said.json()["checks"]}
    assert checks == {
        "invoice-number": ("INV-9", "inv-9", True),
        "invoice-date": ("2026-12-05", None, None),
        "invoice-total": ("11800.50", None, None),
        "buyer-gst-number": (BUYER, SELLER, False),
    }


def test_a_document_without_a_code_says_so(owner):
    document = _document(owner, pdf_with(""))
    said = owner.get(f"/v1/documents/{document}/e-invoice")
    assert said.json() == {"code": None, "checks": []}


def test_a_genuine_code_is_taken_before_another(owner):
    head, _, sign = token().split(".")
    forged = f"{head}.{token(TotInvVal=1).split('.')[1]}.{sign}"
    document = _document(owner, pdf_with(forged, token()))
    said = owner.get(f"/v1/documents/{document}/e-invoice").json()
    assert said["code"]["signature"] == "valid"


def test_only_a_pdf_of_this_workspace_is_read(owner):
    picture = io.BytesIO()
    Image.new("L", (40, 40)).save(picture, "PNG")
    document = _document(owner, picture.getvalue(), "invoice.png")
    assert owner.get(f"/v1/documents/{document}/e-invoice").status_code == 422
    assert owner.get("/v1/documents/none/e-invoice").status_code == 404


def test_a_lost_file_is_said_as_an_error(owner, migrated_db):
    document = _document(owner, pdf_with(token()))
    with migrated_db.begin() as s:
        s.execute(text("update document set storage_key = 'gone'"))
    assert owner.get(f"/v1/documents/{document}/e-invoice").status_code == 500


def test_a_picture_of_another_form_is_refused():
    with pytest.raises(Exception, match="could not be read"):
        reading._grey_picture(b"P6 1 1 255\nabc")
