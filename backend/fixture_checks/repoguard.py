"""Repository guard over tracked files (NFR3.2, BR5.3). Pure: signatures, names and hashes in, findings out.

A real document cannot hide by renaming: the decision uses the file's first bytes (its signature) as well
as its name. ``readers`` computes the signature kind and the hash; nothing here reads a file.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

DOCUMENT_EXTENSIONS = (
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
    ".gif",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".odt",
    ".ods",
)


@dataclass(frozen=True)
class RepoFile:
    path: str  # forward slashes, relative to the repository root
    kind: str  # classify_signature() of the first bytes
    sha256: str


def classify_signature(head: bytes) -> str:
    """Name the document type a file starts like, or ``other``."""
    if head.startswith(b"%PDF-"):
        return "pdf"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "tiff"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return "zip"
    return "other"


def check_repo_files(
    files: Sequence[RepoFile],
    allowed_prefixes: Sequence[str],
    allowed_paths: Collection[str],
    register_hashes: Collection[str],
) -> list[str]:
    """List files that are document types outside the allowed places, or equal a registered hash."""
    findings: list[str] = []
    registered = set(register_hashes)
    for file in files:
        if file.sha256 in registered:
            findings.append(f"{file.path}: content equals a registered real document")
        if file.path in allowed_paths or file.path.startswith(tuple(allowed_prefixes)):
            continue
        if file.path.lower().endswith(DOCUMENT_EXTENSIONS):
            findings.append(f"{file.path}: document file name outside the allowed places")
        if file.kind != "other":
            findings.append(f"{file.path}: {file.kind} content outside the allowed places")
    return findings
