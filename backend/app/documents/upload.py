"""The bytes of one uploaded file, refused when it is larger than any file DueFlow accepts."""

from __future__ import annotations

from fastapi import UploadFile

from app.documents.pdf_check import MAX_BYTES
from app.platform.errors import AppError


def file_bytes(file: UploadFile) -> bytes:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("payload_too_large", "The file is too large.")
    return data
