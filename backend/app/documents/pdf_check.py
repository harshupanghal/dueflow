"""Content checks for an uploaded file: PDF by its bytes, not its name (BR2.3, FR4.2, FR4.3, FR4.4)."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError

MAX_BYTES = 10 * 1024 * 1024
MAX_FILES_PER_CASE = 10
MAGIC = b"%PDF-"


@dataclass(frozen=True)
class Checked:
    ok: bool
    reason: str | None  # too_large | unsupported | empty | corrupted | password_protected
    page_count: int = 0
    content_hash: str = ""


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
