"""The files that go with a message: chosen from the case, shown to the Owner, sent exactly as approved.

The approval is bound to the hash of each file (BR7.4). Every step here fails closed: a file that is
gone, belongs to another case or no longer has the approved content stops the send.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.errors import approval_blocked, validation_failed
from app.platform.models import Document, Draft

# Gives the bytes of a stored document, or None when it cannot be read. Wired in ``services.py``.
ReadOriginal = Callable[[Document], bytes | None]

MAX_ATTACHMENTS = 5
# Mail grows files by a third, and many mail servers refuse messages above 20 to 25 MB.
MAX_TOTAL_BYTES = 15 * 1024 * 1024


def _in_case(
    session: Session, ctx: WorkspaceContext, case_id: str, ids: list[str]
) -> list[Document]:
    """The documents of this case with these ids, in the order asked for."""
    if not ids:
        return []
    found = {
        d.document_id: d
        for d in scoped(session, ctx, Document, "document_id").list(
            Document.document_id.in_(ids), Document.case_id == case_id
        )
    }
    return [found[i] for i in dict.fromkeys(ids) if i in found]


def chosen(session: Session, ctx: WorkspaceContext, case_id: str, ids: list[str]) -> list[str]:
    """The ids to keep on a draft, or a refusal in words."""
    unique = list(dict.fromkeys(ids))
    if len(unique) > MAX_ATTACHMENTS:
        raise validation_failed(
            "attachmentDocumentIds", f"Attach at most {MAX_ATTACHMENTS} documents."
        )
    documents = _in_case(session, ctx, case_id, unique)
    if len(documents) != len(unique):
        raise validation_failed("attachmentDocumentIds", "A document does not belong to this case.")
    if sum(d.size_bytes for d in documents) > MAX_TOTAL_BYTES:
        raise validation_failed(
            "attachmentDocumentIds", "The documents are larger than 15 MB together. Attach fewer."
        )
    return unique


def view(session: Session, ctx: WorkspaceContext, draft: Draft) -> list[dict[str, Any]]:
    """What the Owner sees before approving."""
    return [
        {
            "documentId": d.document_id,
            "name": d.original_name,
            "contentHash": d.content_hash,
            "sizeBytes": d.size_bytes,
        }
        for d in _in_case(session, ctx, draft.case_id, draft.attachment_document_ids)
    ]


def missing(session: Session, ctx: WorkspaceContext, draft: Draft) -> bool:
    ids = set(draft.attachment_document_ids)
    return len(_in_case(session, ctx, draft.case_id, list(ids))) != len(ids)


def load(
    session: Session, ctx: WorkspaceContext, read: ReadOriginal, draft: Draft
) -> list[dict[str, Any]]:
    """The files themselves, each with the hash of the bytes that will be sent (R-04, BR7.4)."""
    if missing(session, ctx, draft):
        raise approval_blocked(["content_changed"])
    files = []
    for d in _in_case(session, ctx, draft.case_id, draft.attachment_document_ids):
        data = read(d)
        if data is None:
            raise approval_blocked(["content_changed"])
        files.append(
            {
                "documentId": d.document_id,
                "name": d.original_name,
                "mimeType": d.mime_type,
                "contentHash": hashlib.sha256(data).hexdigest(),
                "data": data,
            }
        )
    return files
