"""FR4.2: PO and invoice lines from CSV, read without AI and still confirmed by a person."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.documents import csv_lines
from app.documents.pdf_check import check_file
from app.extraction.csv_extract import extract
from app.extraction.handler import build_handlers
from app.platform.job_types import JobFailure
from app.worker import Worker
from tests.u1.apihelp import new_case, signed_in

PO = b"Line,Qty,Unit Price,Note\n1,100,12.50,steel\n\n2,abc,3,\n"


def test_reading_a_line_file() -> None:
    assert check_file(PO).mime_type == "text/csv"
    _, values = extract("po", b'line,quantity,line total\n1,5,"1,250.00"\n')
    assert [(k, v.raw_value if v else None) for k, v in values] == [
        ("po.line.1.quantity", "5"),
        ("po.line.1.lineTotal", "1250.00"),
    ]
    assert dict(extract("po", PO)[1])["po.line.2.quantity"] is None  # never guessed


@pytest.mark.parametrize(
    "data",
    [
        b"just some text",
        b"name,amount\nA,1",
        b"line,qty\n1,2\n1,3",
        b"line,qty\na.b,2",
        b"line,qty,quantity\n1,2,3",
        b"line,qty\n",
        b"\xff\xfe\x00",
        b'line,qty\n"1,2',
    ],
)
def test_other_text_is_not_a_line_file(data: bytes) -> None:
    assert csv_lines.read(data) is None
    with pytest.raises(JobFailure):
        extract("po", data)


@pytest.mark.db
def test_csv_works_with_ai_off(settings, migrated_db, tmp_path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    base = f"/v1/cases/{new_case(client)['caseId']}"

    def upload(name: str, data: bytes, kind: str):
        files = [("files", (name, data, "text/csv"))]
        return client.post(f"{base}/documents", files=files, data={"documentType": kind}).json()

    assert upload("challan.csv", PO, "delivery-evidence")["refused"][0]["reason"] == "unsupported"
    first = upload("po.csv", PO, "po")
    assert first["accepted"], first
    assert upload("inv.csv", b"line,qty\n1,120\n", "invoice")["accepted"]
    assert client.post(f"{base}/extractions").status_code == 202
    worker = Worker(db, build_handlers(settings, db), "t")
    worker.tick()
    worker.drain()

    items = {v["fieldKey"]: v for v in client.get(f"{base}/values").json()["items"]}
    quantity = items["invoice.line.1.quantity"]
    assert (quantity["status"], quantity["source"]["quotedText"]) == ("unconfirmed", "1,120")
