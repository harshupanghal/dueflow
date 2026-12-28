"""Upload, download and orphan sweep (BR2.3, BR2.4, BR2.6, NFR5.3).

Upload order (ADR-002): checks on the bytes first, then one transaction that locks the case row,
checks the count and duplicates and registers the document change (Case first), then one transaction
per file that stores the encrypted original and adds the row. A file that fails to store is removed
and reported; the files accepted before it stay.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, union_all
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import directory
from app.case import service as case_service
from app.documents import csv_lines, pdf_check
from app.documents.store import DocumentStore, StoredFile, StoreError, discard
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, validation_failed
from app.platform.models import CompanyDocument, Document, RecordCopy

DOCUMENT_TYPES = ("po", "invoice", "delivery-evidence", "buyer-receipt", "buyer-email", "other")
ORPHAN_GRACE = timedelta(minutes=30)
_UNSAFE = re.compile(r"[\x00-\x1f\x7f/\\]")


def clean_name(raw: str) -> str:
    name = _UNSAFE.sub("_", raw.strip().rsplit("/", 1)[-1].rsplit("\\", 1)[-1])[:255]
    return name or "document.pdf"


def list_documents(session: Session, ctx: WorkspaceContext, case_id: str) -> list[dict[str, Any]]:
    case_service.get_case(session, ctx, case_id)
    docs = session.execute(
        select(Document)
        .where(Document.workspace_id == ctx.workspace_id, Document.case_id == case_id)
        .order_by(Document.uploaded_at, Document.document_id)
    ).scalars()
    return [directory.document_view(d) for d in docs]


def upload(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    case_id: str,
    files: Sequence[tuple[str, bytes]],
    document_type: str,
    *,
    now: Clock = utc_now,
    check: Callable[[bytes], pdf_check.Checked] = pdf_check.check_file,
) -> dict[str, Any]:
    if document_type not in DOCUMENT_TYPES:
        raise validation_failed("documentType", "Choose a document type from the list.")
    with db.begin() as session:  # a case of another workspace is 404 whatever the files are
        case_service.get_case(session, ctx, case_id)
    refused: list[dict[str, str]] = []
    candidates: list[tuple[str, bytes, pdf_check.Checked]] = []
    for raw_name, data in files:
        name = clean_name(raw_name)
        checked = check(data)
        if (
            checked.ok
            and checked.mime_type == csv_lines.MIME_TYPE
            and document_type
            not in (
                "po",
                "invoice",
            )
        ):
            refused.append({"name": name, "reason": "unsupported"})
        elif checked.ok:
            candidates.append((name, data, checked))
        else:
            refused.append({"name": name, "reason": checked.reason or "corrupted"})

    chosen: list[tuple[str, bytes, pdf_check.Checked]] = []
    if candidates:
        with db.begin() as session:
            case_service.get_case(
                session, ctx, case_id, for_update=True
            )  # serialises uploads to the case
            existing = list(
                session.execute(
                    select(Document.content_hash, Document.document_type).where(
                        Document.workspace_id == ctx.workspace_id, Document.case_id == case_id
                    )
                )
            )
            hashes = {h for h, _ in existing}
            types = {t for _, t in existing}
            count = len(existing)
            for name, data, checked in candidates:
                if count >= pdf_check.MAX_FILES_PER_CASE:
                    refused.append({"name": name, "reason": "too_many_files"})
                elif checked.content_hash in hashes or document_type in types:
                    refused.append({"name": name, "reason": "duplicate"})
                else:
                    chosen.append((name, data, checked))
                    hashes.add(checked.content_hash)
                    types.add(document_type)
                    count += 1
            if chosen:
                case_service.register_document_change(session, ctx, case_id, now=now)

    accepted: list[dict[str, str]] = []
    for name, data, checked in chosen:
        document_id = new_id()
        try:
            stored = store.put(ctx.workspace_id, document_id, data)
        except StoreError:
            refused.append({"name": name, "reason": "not_stored"})
            continue
        try:
            with db.begin() as session:
                session.add(
                    Document(
                        document_id=document_id,
                        workspace_id=ctx.workspace_id,
                        case_id=case_id,
                        document_type=document_type,
                        content_hash=checked.content_hash,
                        original_name=name,
                        mime_type=checked.mime_type,
                        size_bytes=len(data),
                        page_count=checked.page_count,
                        storage_key=stored.storage_key,
                        uploaded_by=ctx.user_id or "",
                        uploaded_at=now(),
                        key_id=stored.key_id,
                        nonce=stored.nonce,
                    )
                )
                session.flush()
                case = case_service.get_case(session, ctx, case_id)
                case_service.add_timeline(
                    session, ctx, case, "document-added", f"Document {name} added", now=now
                )
                record(
                    session,
                    ctx,
                    "document-uploaded",
                    case_id=case_id,
                    ref=("document", document_id),
                    now=now,
                )
        except IntegrityError:  # a concurrent upload won the same type or content: nothing is kept
            discard(store, stored.storage_key)
            refused.append({"name": name, "reason": "duplicate"})
            continue
        accepted.append({"documentId": document_id, "name": name})
    return {"accepted": accepted, "refused": refused}


def download(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    document_id: str,
    *,
    now: Clock = utc_now,
) -> tuple[bytes, str, str]:
    """Return (bytes, file name) of an original in this workspace, and audit the read (NFR2.15)."""
    with db.begin() as session:
        doc = scoped(session, ctx, Document, "document_id").require(
            document_id, what="The document"
        )
        stored = StoredFile(doc.storage_key, doc.key_id, doc.nonce)
        name = doc.original_name
        mime_type = doc.mime_type
        record(
            session,
            ctx,
            "document-viewed",
            case_id=doc.case_id,
            ref=("document", doc.document_id),
            now=now,
        )
    try:
        return store.get(ctx.workspace_id, document_id, stored), name, mime_type
    except StoreError as exc:
        raise AppError("server_error", "The file could not be read.") from exc


def original_reader(store: DocumentStore) -> Callable[[Document], bytes | None]:
    """For other modules: the bytes of a document they may already see, or None if unreadable."""

    def read(doc: Document) -> bytes | None:
        try:
            return store.get(
                doc.workspace_id,
                doc.document_id,
                StoredFile(doc.storage_key, doc.key_id, doc.nonce),
            )
        except StoreError:
            return None

    return read


def sweep_orphans(
    db: Database, store: DocumentStore, *, now: Clock = utc_now, grace: timedelta = ORPHAN_GRACE
) -> int:
    """Delete stored files older than ``grace`` that no live row points to (BR2.6)."""
    cutoff: datetime = now() - grace
    old = [(key, at) for key, at in store.entries() if at < cutoff]
    if not old:
        return 0
    with db.begin() as session:
        known = set(
            session.execute(
                union_all(
                    select(Document.storage_key),
                    select(RecordCopy.storage_key).where(RecordCopy.removed_at.is_(None)),
                    select(CompanyDocument.storage_key).where(CompanyDocument.removed_at.is_(None)),
                )
            ).scalars()
        )
    removed = 0
    for key, _ in old:
        if key not in known:
            store.delete(key)
            removed += 1
    return removed
