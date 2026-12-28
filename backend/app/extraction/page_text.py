"""The text of each page of a document. Scans and images are read by Tesseract on this machine.

Needs the ``tesseract`` program (with the ``eng`` and ``hin`` languages) and ``pdftoppm`` (poppler).
Nothing is sent anywhere, and the text is never logged.
"""

from __future__ import annotations

import io
import subprocess
import tempfile
import threading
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
LONGEST_SIDE = 7_000  # pixels: A3 at full sharpness; a larger page is drawn smaller, not refused
_at_once = threading.BoundedSemaphore(2)  # reading scans takes a processor and much memory each


def run_program(
    command: list[str], data: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    try:
        with _at_once:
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


def _sharpness(pdf: Path, page: int) -> list[str]:
    """A PDF may name any page size, and a few bytes could ask for a picture of many gigabytes."""
    try:
        found = PdfReader(pdf).pages[page - 1]
        inches = max(found.mediabox.width, found.mediabox.height) * found.user_unit / 72
    except Exception:  # noqa: BLE001 - as in _pdf_pages
        raise JobFailure("document_unreadable") from None
    return ["-scale-to", str(LONGEST_SIDE)] if inches * int(DPI) > LONGEST_SIDE else ["-r", DPI]


def render_page(pdf: Path, page: int, form: str = "-png") -> bytes:
    done = run_program(
        ["pdftoppm", *_sharpness(pdf, page), form, "-f", str(page), "-l", str(page), str(pdf)]
    )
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
