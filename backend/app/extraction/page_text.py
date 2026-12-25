"""The text of each page of a document. Scans and images are read by Tesseract on this machine.

Needs the ``tesseract`` program (with the ``eng`` and ``hin`` languages) and ``pdftoppm`` (poppler).
Nothing is sent anywhere, and the text is never logged.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from pypdf import PdfReader

from app.platform.errors import AppError, validation_failed
from app.platform.job_types import JobFailure

OCR_BELOW_CHARACTERS = 20  # a page with less text than this is treated as a scan
MAX_OCR_PAGES = 20
TIMEOUT_SECONDS = 60
DPI = "300"


def run_program(
    command: list[str], data: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(  # noqa: S603 - fixed program names, no shell, no user text in arguments
            command, input=data, capture_output=True, timeout=TIMEOUT_SECONDS, check=False
        )
    except FileNotFoundError:
        raise JobFailure("ocr_unavailable") from None
    except subprocess.TimeoutExpired:
        raise JobFailure("document_unreadable") from None


def ocr_image(image: bytes, *output: str) -> str:
    """The text, or with ``"tsv"`` one row per word saying where it stands."""
    for languages in ("eng+hin", "eng"):  # Hindi data may not be installed
        done = run_program(["tesseract", "stdin", "stdout", "-l", languages, *output], image)
        if done.returncode == 0:
            return done.stdout.decode("utf-8", errors="replace")
    raise JobFailure("document_unreadable")


def render_page(pdf: Path, page: int) -> bytes:
    done = run_program(["pdftoppm", "-r", DPI, "-png", "-f", str(page), "-l", str(page), str(pdf)])
    if done.returncode != 0 or not done.stdout:
        raise JobFailure("document_unreadable")
    return done.stdout


def _pdf_pages(data: bytes, max_scans: int) -> list[str]:
    try:
        pages = [(page.extract_text() or "") for page in PdfReader(io.BytesIO(data)).pages]
    except Exception:  # noqa: BLE001 - an unreadable file is reported, its text is never shown
        raise JobFailure("document_unreadable") from None
    scans = [i for i, text in enumerate(pages) if len(text.strip()) < OCR_BELOW_CHARACTERS]
    if not scans:
        return pages
    if len(scans) > max_scans:
        raise JobFailure("document_unreadable")
    with tempfile.TemporaryDirectory() as folder:  # the decrypted copy is removed right after
        pdf = Path(folder) / "scan.pdf"
        pdf.write_bytes(data)
        for index in scans:
            pages[index] = ocr_image(render_page(pdf, index + 1))
    return pages


def page_texts(data: bytes, mime_type: str, max_scans: int = MAX_OCR_PAGES) -> list[str]:
    if mime_type == "text/plain":
        return [data.decode("utf-8", errors="replace")]
    if mime_type.startswith("image/"):
        return [ocr_image(data)]
    return _pdf_pages(data, max_scans)


@contextmanager
def refused_in_words(max_scans: int) -> Iterator[None]:
    """For a person who waits for the reading: a failure as a refusal of their file."""
    try:
        yield
    except JobFailure as exc:
        if exc.reason == "ocr_unavailable":
            raise AppError("server_error", "Scanned pages cannot be read right now.") from exc
        raise validation_failed(
            "file",
            f"This file could not be read. A scan can have up to {max_scans} pages; a PDF saved "
            "from a word processor can have more.",
        ) from exc
