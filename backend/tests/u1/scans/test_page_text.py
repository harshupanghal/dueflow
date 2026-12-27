"""Reading pages: text layer first, local OCR for scans and images."""

from __future__ import annotations

import shutil
import subprocess

import pytest

from app.documents import pdf_check
from app.extraction import page_text
from app.platform.job_types import JobFailure
from tests.u1.apihelp import PO_LINES, build_pdf

PNG = pdf_check.PNG_MAGIC + b"\x00\x00\x00\rIHDR" + (10).to_bytes(4, "big") * 2


def fake(monkeypatch, outputs: dict[str, tuple[int, bytes]]) -> list[list[str]]:
    calls: list[list[str]] = []

    def run(command, **kwargs):
        calls.append(command)
        code, out = outputs[command[0]]
        return subprocess.CompletedProcess(command, code, out, b"")

    monkeypatch.setattr(page_text.subprocess, "run", run)
    return calls


def test_a_pdf_with_text_is_never_sent_to_ocr(monkeypatch) -> None:
    calls = fake(monkeypatch, {})
    assert "PO" in page_text.page_texts(build_pdf(PO_LINES), "application/pdf")[0]
    assert calls == []


def test_a_scanned_page_is_rendered_then_read(monkeypatch) -> None:
    calls = fake(monkeypatch, {"pdftoppm": (0, b"png"), "tesseract": (0, b"Scanned words")})
    assert page_text.page_texts(build_pdf([]), "application/pdf") == ["Scanned words"]
    assert [c[0] for c in calls] == ["pdftoppm", "tesseract"]


def test_images_and_email_text(monkeypatch) -> None:
    fake(monkeypatch, {"tesseract": (0, b"from the image")})
    assert page_text.page_texts(PNG, "image/png") == ["from the image"]
    assert page_text.page_texts("नमस्कार".encode(), "text/plain") == ["नमस्कार"]


def test_missing_ocr_program_and_failed_reading(monkeypatch) -> None:
    def missing(command, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(page_text.subprocess, "run", missing)
    with pytest.raises(JobFailure, match="ocr_unavailable"):
        page_text.ocr_image(PNG)
    fake(monkeypatch, {"tesseract": (1, b""), "pdftoppm": (1, b"")})
    for data, mime in ((PNG, "image/png"), (build_pdf([]), "application/pdf")):
        with pytest.raises(JobFailure, match="document_unreadable"):
            page_text.page_texts(data, mime)


@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract is not installed")
def test_real_ocr_of_a_rendered_page(tmp_path) -> None:
    pdf = tmp_path / "po.pdf"
    pdf.write_bytes(build_pdf(PO_LINES))
    assert "PO" in page_text.ocr_image(page_text.render_page(pdf, 1))


def _page_of(tmp_path, size: tuple[int, int]):
    from pypdf import PdfWriter

    writer, pdf = PdfWriter(), tmp_path / "page.pdf"
    writer.add_blank_page(*size)
    writer.write(pdf)
    return pdf


def test_a_huge_page_is_drawn_smaller_instead_of_filling_the_memory(monkeypatch, tmp_path) -> None:
    calls = fake(monkeypatch, {"pdftoppm": (0, b"png")})
    page_text.render_page(_page_of(tmp_path, (595, 842)), 1)
    page_text.render_page(_page_of(tmp_path, (14_400, 14_400)), 1)
    assert [c[1:3] for c in calls] == [["-r", "300"], ["-scale-to", "7000"]]


def test_a_picture_that_claims_too_many_pixels_is_refused() -> None:
    def jpeg(side: int) -> bytes:
        size = side.to_bytes(2, "big") * 2
        return b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc0\x00\x11\x08" + size + b"\x03"

    assert pdf_check.check_file(jpeg(4000)).ok
    assert pdf_check.check_file(jpeg(65_000)).reason == "corrupted"


def test_image_and_email_content_checks() -> None:
    assert pdf_check.check_file(PNG).mime_type == "image/png"
    assert pdf_check.check_file(pdf_check.JPEG_MAGIC + b"x").mime_type == "image/jpeg"
    huge = PNG[:16] + (100_000).to_bytes(4, "big") * 2
    assert pdf_check.check_file(huge).reason == "corrupted"
    assert pdf_check.check_file(b"hello").reason == "unsupported"
    assert pdf_check.check_email_text(b"  ").reason == "empty"
    assert pdf_check.check_email_text(b"a" * 20_001).reason == "too_large"
