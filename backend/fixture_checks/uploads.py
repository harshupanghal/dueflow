"""The files uploaded for a pack, taken from the index only (NFR2.6). Pure.

Ground truth never reaches the model under test: the list is the index's ``documents`` and nothing
else, and an entry that is, or hashes like, the ground-truth file is refused outright. U15 reads the
ground truth through a separate call after the run.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

_SHA256 = re.compile(r"[0-9a-f]{64}")
_BARE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class UploadError(ValueError):
    """The index entry cannot give a safe upload list. The message never contains a file name."""


def _looks_like_ground_truth(name: str) -> bool:
    return name.lower().startswith("ground-truth")


def upload_list(entry: Mapping[str, object]) -> list[str]:
    """The document names to upload for one index entry, in index order."""
    documents = entry.get("documents")
    ground_truth_hash = entry.get("groundTruthHash")
    if not isinstance(documents, list) or not documents:
        raise UploadError("index entry has no document list")
    if not isinstance(ground_truth_hash, str) or _SHA256.fullmatch(ground_truth_hash) is None:
        raise UploadError("index entry has no valid ground-truth hash")
    names: list[str] = []
    for document in documents:
        if not isinstance(document, Mapping):
            raise UploadError("document entry is not a mapping")
        name = document.get("documentId")
        digest = document.get("contentHash")
        if not isinstance(name, str) or _BARE_NAME.fullmatch(name) is None or ".." in name:
            raise UploadError("document name is not a bare file name")
        if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
            raise UploadError("document has no valid hash")
        if _looks_like_ground_truth(name) or digest == ground_truth_hash:
            raise UploadError("a document entry is ground truth")
        if name in names:
            raise UploadError("duplicate document name")
        names.append(name)
    return names


def check_upload_list(entry: Mapping[str, object], names: Sequence[str]) -> list[str]:
    """Compare a proposed upload list with what the index allows."""
    try:
        allowed = upload_list(entry)
    except UploadError:
        return ["index entry cannot give an upload list"]
    findings: list[str] = []
    if any(name not in allowed for name in names):
        findings.append("upload list holds a name that is not an indexed document")
    if any(_looks_like_ground_truth(name) for name in names):
        findings.append("upload list holds ground truth")
    if any(name not in names for name in allowed):
        findings.append("upload list differs from the indexed documents")
    return findings
