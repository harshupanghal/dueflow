"""A supplier's PDF read into lines for a person to check, through the API and the real programs."""

from __future__ import annotations

import shutil
import subprocess

import pytest
from sqlalchemy import func, select

from app.extraction import page_text, page_words
from app.platform.models import ProcurementLine
from tests.u1.procurement.pdf_table import QUOTATION, TITLES, pdf_of, row
from tests.u1.procurement.test_procurement_api import _quotation, _quote, env

__all__ = ["env"]
pytestmark = pytest.mark.db

needs_poppler = pytest.mark.skipif(not shutil.which("pdftotext"), reason="poppler not installed")


def _draft(client, data: bytes, name: str = "quote.pdf"):
    return client.post(
        "/v1/procurement/line-drafts", files={"file": (name, data, "application/pdf")}
    )


@needs_poppler
def test_a_pdf_is_read_and_nothing_is_saved_until_a_person_adds_it(env) -> None:
    client, _, db, purchase = env
    r = _draft(client, pdf_of(QUOTATION))
    assert r.status_code == 200, r.text
    body = r.json()
    rod, bolt = body["lines"]
    assert (rod["item"], rod["quantity"], rod["unit"], rod["unitPrice"], rod["check"]) == (
        "MS-10",
        "1250.5",
        "kg",
        "62.00",
        None,
    )
    assert rod["description"] == "MS rod 10 mm bright, IS 2062"
    assert (bolt["item"], bolt["unit"], bolt["unitPrice"]) == ("BOLT", "nos", "4.50")
    assert (body["goods"], body["pageCount"], body["fileName"]) == ("82031.00", 1, "quote.pdf")
    assert body["scannedPages"] == body["emptyPages"] == body["notRead"] == []
    with db.begin() as s:
        assert s.scalar(select(func.count()).select_from(ProcurementLine)) == 0

    csv = "item,unit,quantity,unit price\n" + "\n".join(
        f"{x['item']},{x['unit']},{x['quantity']},{x['unitPrice']}" for x in body["lines"]
    )
    added = _quote(client, purchase, "Steel Mart", csv).json()
    assert _quotation(added, "Steel Mart")["goods"] == "82031.00"


@needs_poppler
def test_a_line_that_cannot_be_read_leaves_the_sum_unknown(env) -> None:
    client, *_ = env
    page = [*row(100, *TITLES), *row(120, "1", "MS-10", "Rod", "on request 5", "kg", "62.00")]
    body = _draft(client, pdf_of(page, [(50, 50, "Terms and conditions")])).json()
    assert (body["goods"], body["lines"][0]["quantity"]) == (None, "")
    assert body["emptyPages"] == [2]


@needs_poppler
def test_files_that_give_no_lines_are_refused_in_words(env) -> None:
    client, *_ = env
    for data, words in (
        (pdf_of([(50, 50, "Dear Sir, our best price is 62 per kg.")]), "No table of lines"),
        (pdf_of(*[QUOTATION] * 21), "up to 20 pages"),
        (b"item,qty,rate\nA,1,2\n", "Choose a PDF, PNG or JPEG"),
        (b"%PDF-1.4 broken", "cannot be opened"),
    ):
        r = _draft(client, data)
        assert r.status_code == 422
        assert words in r.text


def test_signing_in_is_needed(env) -> None:
    client, *_ = env
    client.cookies.clear()
    assert _draft(client, pdf_of(QUOTATION)).status_code == 401


def _programs(monkeypatch, **outputs: tuple[int, str]) -> list[str]:
    ran = []

    def run(command, **kwargs):
        ran.append(command[0])
        code, out = outputs[command[0]]
        return subprocess.CompletedProcess(command, code, out.encode(), b"")

    monkeypatch.setattr(page_text.subprocess, "run", run)
    return ran


TABLE = (
    "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    "1\t1\t0\t0\t0\t0\t0\t0\t600\t800\t-1\t\n"
    "5\t1\t1\t1\t1\t1\t10\t20\t30\t12\t96.5\tRate\n"
    "5\t1\t1\t1\t1\t2\t50\t20\t30\t12\t31.0\t6Z\n"
    "5\t1\t1\t1\t1\t3\t90\t20\t30\t12\t95.0\t \n"
)


def test_a_scan_says_where_its_words_stand_and_which_are_in_doubt(monkeypatch) -> None:
    ran = _programs(monkeypatch, pdftotext=(0, ""), pdftoppm=(0, "png"), tesseract=(0, TABLE))
    pages, scans = page_words.page_words(pdf_of([], []), "application/pdf", 2, 5)
    assert [(w.text, w.left, w.sure) for w in pages[1]] == [
        ("Rate", 10.0, True),
        ("6Z", 50.0, False),
    ]
    assert (scans, ran.count("tesseract")) == ([1, 2], 2)
    assert page_words.page_words(b"image", "image/png", 1, 5)[1] == [1]


def test_too_many_scans_or_a_failed_program_is_refused(env, monkeypatch) -> None:
    client, *_ = env
    _programs(monkeypatch, pdftotext=(0, ""))
    assert "up to 5 pages" in _draft(client, pdf_of(*[[]] * 6)).text
    _programs(monkeypatch, pdftotext=(1, ""))
    assert _draft(client, pdf_of(QUOTATION)).status_code == 422


@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract is not installed")
def test_a_real_scan_is_read_and_marked_as_one(env, tmp_path) -> None:
    client, *_ = env
    pdf = tmp_path / "q.pdf"
    pdf.write_bytes(pdf_of(QUOTATION))
    body = _draft(client, page_text.render_page(pdf, 1), "scan.png").json()
    assert body["scannedPages"] == [1]
    assert [x["item"] for x in body["lines"]] == ["MS-10", "BOLT"]
