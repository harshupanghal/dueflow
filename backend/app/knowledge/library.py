"""The company's own documents: add, approve, remove and open, each only by who may see it.

Anyone may add a document; only an Owner approves or removes one, and only an approved one is ever
searched. The text is read once, when the document is added, on this machine: no AI is involved.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.audit.recorder import record
from app.documents.service import clean_name
from app.documents.store import DocumentStore, StoredFile, StoreError
from app.documents.upload import page_file
from app.extraction.page_text import page_texts
from app.knowledge.words import passages, terms
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, conflict, not_found, validation_failed
from app.platform.job_types import JobFailure
from app.platform.models import CompanyDocument, DocumentPassage
from app.procurement.purchases import clean_text

MAX_PAGES = 200
MAX_SCANS = 5  # reading a scanned page takes seconds, and the person waits for it


@dataclass(frozen=True)
class NewDocument:
    filename: str
    data: bytes
    title: str
    kind: str
    audience: str


def visible(ctx: WorkspaceContext) -> ColumnElement[bool]:
    """The documents this person may know of; every read of them goes through this."""
    mine = CompanyDocument.workspace_id == ctx.workspace_id
    live = CompanyDocument.removed_at.is_(None)
    return mine & live if ctx.is_owner else mine & live & (CompanyDocument.audience == "everyone")


def _find(session: Session, ctx: WorkspaceContext, document_id: str) -> CompanyDocument:
    row = session.execute(
        select(CompanyDocument)
        .where(visible(ctx), CompanyDocument.document_id == document_id)
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        raise not_found("The document")
    return row


def _read_pages(data: bytes, mime_type: str) -> list[str]:
    try:
        return page_texts(data, mime_type, MAX_SCANS)
    except JobFailure as exc:
        if exc.reason == "ocr_unavailable":
            raise AppError("server_error", "Scanned pages cannot be read right now.") from exc
        raise validation_failed(
            "file",
            f"This file could not be read. A scan can have up to {MAX_SCANS} pages; a PDF saved "
            "from a word processor can have more.",
        ) from exc


def add_document(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    new: NewDocument,
    *,
    now: Clock = utc_now,
) -> None:
    title = clean_text(new.title, "title", 120)
    if new.audience == "owners" and not ctx.is_owner:
        raise validation_failed("audience", "Only an Owner can add a document for Owners.")
    checked = page_file(new.data)
    if checked.page_count > MAX_PAGES:
        raise validation_failed("file", f"A document can have up to {MAX_PAGES} pages.")
    pages = [passages(page) for page in _read_pages(new.data, checked.mime_type)]
    if not any(pages):
        raise validation_failed("file", "No text could be read in this file.")
    document_id = new_id()
    stored: StoredFile | None = None
    try:
        with db.begin() as session:
            stored = store.put(ctx.workspace_id, document_id, new.data)
            session.add(
                CompanyDocument(
                    document_id=document_id,
                    workspace_id=ctx.workspace_id,
                    title=title,
                    kind=new.kind,
                    audience=new.audience,
                    original_name=clean_name(new.filename),
                    mime_type=checked.mime_type,
                    page_count=len(pages),
                    unread_pages=[n for n, found in enumerate(pages, start=1) if not found],
                    content_hash=checked.content_hash,
                    storage_key=stored.storage_key,
                    key_id=stored.key_id,
                    nonce=stored.nonce,
                    added_by=ctx.user_id or "",
                    added_at=now(),
                )
            )
            session.flush()
            session.add_all(
                DocumentPassage(
                    passage_id=new_id(),
                    workspace_id=ctx.workspace_id,
                    document_id=document_id,
                    page=number,
                    position=position,
                    text=text,
                    terms=sorted(terms(text)),
                )
                for number, found in enumerate(pages, start=1)
                for position, text in enumerate(found)
            )
            ref = ("company_document", document_id)
            record(session, ctx, "knowledge-document-added", ref=ref, now=now)
    except StoreError as exc:
        raise AppError("server_error", "The file could not be saved.") from exc
    except IntegrityError as exc:
        if stored is not None:
            store.delete(stored.storage_key)
        raise conflict("same_file", "This file was already added.") from exc


def approve(
    session: Session, ctx: WorkspaceContext, document_id: str, *, now: Clock = utc_now
) -> None:
    """From now on it is searched, in place of the approved document of the same title, if any."""
    row = _find(session, ctx, document_id)
    if row.approved_at is not None:
        raise conflict("already_approved", "This document was already approved.")
    for former in scoped(session, ctx, CompanyDocument, "document_id").list(
        func.lower(CompanyDocument.title) == row.title.lower(), in_force()
    ):
        former.replaced_at = now()
    session.flush()  # the former one leaves before this one takes its title
    row.approved_by, row.approved_at = ctx.user_id, now()
    try:
        session.flush()
    except IntegrityError as exc:
        raise conflict("title_taken", "Another document of this title was just approved.") from exc
    ref = ("company_document", document_id)
    record(session, ctx, "knowledge-document-approved", ref=ref, now=now)


def in_force() -> ColumnElement[bool]:
    return (
        CompanyDocument.approved_at.is_not(None)
        & CompanyDocument.replaced_at.is_(None)
        & CompanyDocument.removed_at.is_(None)
    )


def remove(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    document_id: str,
    *,
    now: Clock = utc_now,
) -> None:
    """The row stays, with who and when; its text goes at once and its file right after."""
    with db.begin() as session:
        row = _find(session, ctx, document_id)
        row.removed_by, row.removed_at = ctx.user_id, now()
        session.execute(
            delete(DocumentPassage).where(
                DocumentPassage.workspace_id == ctx.workspace_id,
                DocumentPassage.document_id == document_id,
            )
        )
        ref = ("company_document", document_id)
        record(session, ctx, "knowledge-document-removed", ref=ref, now=now)
        key = row.storage_key
    store.delete(key)


def open_document(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    document_id: str,
    *,
    now: Clock = utc_now,
) -> tuple[bytes, str, str]:
    """(bytes, file name, type); the reading is audited."""
    with db.begin() as session:
        row = _find(session, ctx, document_id)
        stored = StoredFile(row.storage_key, row.key_id, row.nonce)
        name, mime_type = row.original_name, row.mime_type
        ref = ("company_document", document_id)
        record(session, ctx, "knowledge-document-viewed", ref=ref, now=now)
    try:
        return store.get(ctx.workspace_id, document_id, stored), name, mime_type
    except StoreError as exc:
        raise AppError("server_error", "The file could not be read.") from exc
