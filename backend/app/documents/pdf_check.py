"""Content checks for an uploaded file: PDF, PNG or JPEG by its bytes, not its name (BR2.3, FR4.2, FR4.3, FR4.4)."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.documents import csv_lines

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES_PER_CASE = 10
MAGIC = b"%PDF-"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"
MAX_IMAGE_PIXELS = 50_000_000
MAX_EMAIL_CHARACTERS = 20_000


@dataclass(frozen=True)
class Checked:
    ok: bool
    reason: str | None  # too_large | unsupported | empty | corrupted | password_protected
    page_count: int = 0
    content_hash: str = ""
    mime_type: str = "application/pdf"


def check_pdf(data: bytes) -> Checked:
    if len(data) == 0:
        return Checked(ok=False, reason="empty")
    if len(data) > MAX_BYTES:
        return Checked(ok=False, reason="too_large")
    if not data.startswith(MAGIC):
        return Checked(ok=False, reason="unsupported")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            return Checked(ok=False, reason="password_protected")
        pages = len(reader.pages)
    except (
        PyPdfError,
        ValueError,
        KeyError,
        OSError,
        RecursionError,
        TypeError,
        IndexError,
        AttributeError,
    ):
        return Checked(ok=False, reason="corrupted")
    if pages < 1:
        return Checked(ok=False, reason="corrupted")
    return Checked(
        ok=True, reason=None, page_count=pages, content_hash=hashlib.sha256(data).hexdigest()
    )


def _accepted(data: bytes, mime_type: str) -> Checked:
    digest = hashlib.sha256(data).hexdigest()
    return Checked(ok=True, reason=None, page_count=1, content_hash=digest, mime_type=mime_type)


def _jpeg_pixels(data: bytes) -> int | None:
    """Width times height as the picture itself says, or None when it does not say."""
    at = 2
    while at + 9 <= len(data) and data[at] == 0xFF:
        marker, length = data[at + 1], int.from_bytes(data[at + 2 : at + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = data[at + 5 : at + 7], data[at + 7 : at + 9]
            return int.from_bytes(height, "big") * int.from_bytes(width, "big")
        at += 2 + max(length, 2)
    return None


def check_file(data: bytes) -> Checked:
    """A PDF, a PNG or JPEG image, or a CSV file of lines."""
    if 0 < len(data) <= MAX_BYTES and not data.startswith((MAGIC, PNG_MAGIC, JPEG_MAGIC)):
        if csv_lines.read(data) is not None:
            return _accepted(data, csv_lines.MIME_TYPE)
    if len(data) > MAX_BYTES or not data.startswith((PNG_MAGIC, JPEG_MAGIC)):
        return check_pdf(data)
    if data.startswith(JPEG_MAGIC):
        if (_jpeg_pixels(data) or 0) > MAX_IMAGE_PIXELS:
            return Checked(ok=False, reason="corrupted")
        return _accepted(data, "image/jpeg")
    width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if not 0 < width * height <= MAX_IMAGE_PIXELS:
        return Checked(ok=False, reason="corrupted")
    return _accepted(data, "image/png")


def check_email_text(data: bytes) -> Checked:
    text = data.decode("utf-8", errors="replace")
    if not text.strip():
        return Checked(ok=False, reason="empty")
    if len(text) > MAX_EMAIL_CHARACTERS:
        return Checked(ok=False, reason="too_large")
    return _accepted(data, "text/plain")
