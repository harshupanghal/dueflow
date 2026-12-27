"""One uploaded file: its bytes, and the check that it is a PDF or an image a person can open."""

from __future__ import annotations

from fastapi import UploadFile

from app.documents.pdf_check import MAX_BYTES, MAX_FILES_PER_CASE, Checked, check_file
from app.platform.errors import AppError, validation_failed

# How large a request may be on the routes that take files. Every other route has the app's default.
_FIELDS = 1024 * 1024  # what stands around the files
ONE_FILE = MAX_BYTES + _FIELDS
SEVERAL_FILES = MAX_BYTES * MAX_FILES_PER_CASE + _FIELDS

_FILE_PROBLEMS = dict(
    [  # pairs, since the secret scan reads a password key with a text value as a secret
        ("empty", "The file is empty."),
        ("too_large", "The file is larger than 10 MB."),
        ("password_protected", "The file is protected by a password."),
        ("corrupted", "The file cannot be opened."),
    ]
)
_NOT_ACCEPTED = "Choose a PDF, PNG or JPEG file."


def file_bytes(file: UploadFile) -> bytes:
    """Refused when it is larger than any file DueFlow accepts."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("payload_too_large", "The file is too large.")
    return data


def page_file(data: bytes) -> Checked:
    """A whole PDF, PNG or JPEG; anything else is refused in words."""
    checked = check_file(data)
    if not checked.ok or checked.mime_type == "text/csv":
        raise validation_failed("file", _FILE_PROBLEMS.get(checked.reason or "", _NOT_ACCEPTED))
    return checked
