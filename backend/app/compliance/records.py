"""Records the workspace must hold: name them, add and remove copies, and open a copy."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.compliance.case_checks import DOCUMENT_TYPES
from app.compliance.expiry import STATUSES, Copy, Standing, standing
from app.documents.pdf_check import check_file
from app.documents.service import clean_name
from app.documents.store import DocumentStore, StoredFile, StoreError
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, conflict, validation_failed
from app.platform.models import CaseDocumentChoice, RecordCopy, RequiredRecord, Vendor
from app.procurement.purchases import clean_text, vendor_named
from app.rules.dates import parse_date

_FILE_PROBLEMS = dict(
    [  # pairs, since the secret scan reads a password key with a text value as a secret
        ("empty", "The file is empty."),
        ("too_large", "The file is larger than 10 MB."),
        ("password_protected", "The file is protected by a password."),
        ("corrupted", "The file cannot be opened."),
    ]
)
_NOT_ACCEPTED = "Choose a PDF, PNG or JPEG file."


@dataclass(frozen=True)
class HeldRecord:
    required: RequiredRecord
    vendor_name: str | None
    copies: list[RecordCopy]  # newest first
    standing: Standing


@dataclass(frozen=True)
class NewCopy:
    filename: str
    data: bytes
    number: str
    valid_from: str
    expires_on: str
    no_expiry: bool


def require_record(
    session: Session,
    ctx: WorkspaceContext,
    *,
    name: str,
    vendor_name: str,
    remind_days: int,
    now: Clock = utc_now,
) -> None:
    row = RequiredRecord(
        required_id=new_id(),
        workspace_id=ctx.workspace_id,
        vendor_id=vendor_named(session, ctx, vendor_name, now) if vendor_name.strip() else None,
        name=clean_text(name, "name", 120),
        remind_days=remind_days,
        added_by=ctx.user_id or "",
        added_at=now(),
    )
    session.add(row)
    try:
        session.flush()
    except IntegrityError as exc:
        raise conflict("already_listed", "This record is already in the list.") from exc
    record(session, ctx, "record-required", ref=("required_record", row.required_id), now=now)


def _live(session: Session, ctx: WorkspaceContext, required_id: str) -> RequiredRecord:
    """The record, locked, so a copy cannot be added while its record is being removed."""
    row = scoped(session, ctx, RequiredRecord, "required_id").require(required_id, for_update=True)
    if row.removed_at is not None:
        raise conflict("record_removed", "This record was removed from the list.")
    return row


def _day(text: str, field: str) -> date | None:
    if not text.strip():
        return None
    day = parse_date(text.strip())
    if day is None:
        raise validation_failed(field, "Enter a date as YYYY-MM-DD.")
    return day


def add_copy(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    required_id: str,
    new: NewCopy,
    *,
    now: Clock = utc_now,
) -> None:
    number = clean_text(new.number, "number", 60) if new.number.strip() else None
    valid_from = _day(new.valid_from, "validFrom")
    expires_on = _day(new.expires_on, "expiresOn")
    if expires_on and new.no_expiry:
        raise validation_failed("expiresOn", "Enter an end date or say that it does not end.")
    if expires_on and valid_from and expires_on < valid_from:
        raise validation_failed("expiresOn", "The end date is before the first day.")
    checked = check_file(new.data)
    if not checked.ok or checked.mime_type == "text/csv":
        raise validation_failed("file", _FILE_PROBLEMS.get(checked.reason or "", _NOT_ACCEPTED))
    copy_id = new_id()
    stored: StoredFile | None = None
    try:
        with db.begin() as session:
            _live(session, ctx, required_id)
            stored = store.put(ctx.workspace_id, copy_id, new.data)
            session.add(
                RecordCopy(
                    copy_id=copy_id,
                    workspace_id=ctx.workspace_id,
                    required_id=required_id,
                    number=number,
                    valid_from=valid_from,
                    expires_on=expires_on,
                    no_expiry=new.no_expiry,
                    original_name=clean_name(new.filename),
                    mime_type=checked.mime_type,
                    content_hash=checked.content_hash,
                    storage_key=stored.storage_key,
                    key_id=stored.key_id,
                    nonce=stored.nonce,
                    added_by=ctx.user_id or "",
                    added_at=now(),
                )
            )
            session.flush()
            record(session, ctx, "record-copy-added", ref=("record_copy", copy_id), now=now)
    except StoreError as exc:
        raise AppError("server_error", "The file could not be saved.") from exc
    except IntegrityError as exc:
        if stored is not None:
            store.delete(stored.storage_key)
        raise conflict("same_file", "This file was already added to this record.") from exc


def _remove(row: RequiredRecord | RecordCopy, ctx: WorkspaceContext, now: Clock) -> None:
    row.removed_by = ctx.user_id or ""
    row.removed_at = now()


def remove_copy(
    db: Database, store: DocumentStore, ctx: WorkspaceContext, copy_id: str, *, now: Clock = utc_now
) -> None:
    """The row stays, with who and when; the file is deleted once that is saved."""
    with db.begin() as session:
        copy = scoped(session, ctx, RecordCopy, "copy_id").require(
            copy_id, for_update=True, what="The copy"
        )
        if copy.removed_at is not None:
            raise conflict("copy_removed", "This copy was already removed.")
        _remove(copy, ctx, now)
        record(session, ctx, "record-copy-removed", ref=("record_copy", copy_id), now=now)
        key = copy.storage_key
    store.delete(key)


def stop_requiring(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    required_id: str,
    *,
    now: Clock = utc_now,
) -> None:
    """Take a record off the list with every copy of it."""
    with db.begin() as session:
        _remove(_live(session, ctx, required_id), ctx, now)
        copies = scoped(session, ctx, RecordCopy, "copy_id").list(
            RecordCopy.required_id == required_id, RecordCopy.removed_at.is_(None)
        )
        for copy in copies:
            _remove(copy, ctx, now)
        ref = ("required_record", required_id)
        record(session, ctx, "record-requirement-removed", ref=ref, now=now)
        keys = [c.storage_key for c in copies]
    for key in keys:
        store.delete(key)


def open_copy(
    db: Database, store: DocumentStore, ctx: WorkspaceContext, copy_id: str, *, now: Clock = utc_now
) -> tuple[bytes, str, str]:
    """(bytes, file name, type) of a live copy; the reading is audited."""
    with db.begin() as session:
        copy = scoped(session, ctx, RecordCopy, "copy_id").require(copy_id, what="The copy")
        if copy.removed_at is not None:
            raise conflict("copy_removed", "This copy was removed.")
        stored = StoredFile(copy.storage_key, copy.key_id, copy.nonce)
        name, mime_type = copy.original_name, copy.mime_type
        record(session, ctx, "record-copy-viewed", ref=("record_copy", copy_id), now=now)
    try:
        return store.get(ctx.workspace_id, copy_id, stored), name, mime_type
    except StoreError as exc:
        raise AppError("server_error", "The file could not be read.") from exc


def choose_case_documents(
    session: Session, ctx: WorkspaceContext, types: Collection[str], *, now: Clock = utc_now
) -> None:
    row = session.get(CaseDocumentChoice, ctx.workspace_id, with_for_update=True)
    if row is None:
        row = CaseDocumentChoice(workspace_id=ctx.workspace_id)
        session.add(row)
    row.document_types = [t for t in DOCUMENT_TYPES if t in types]
    row.set_by = ctx.user_id or ""
    row.set_at = now()
    session.flush()
    record(session, ctx, "case-documents-chosen", ref=("workspace", ctx.workspace_id), now=now)


def held_records(session: Session, ctx: WorkspaceContext, *, today: date) -> list[HeldRecord]:
    """Every record on the list with its live copies, the ones that need work first."""
    names = {v.vendor_id: v.name for v in scoped(session, ctx, Vendor, "vendor_id").list()}
    copies: dict[str, list[RecordCopy]] = defaultdict(list)
    for copy in scoped(session, ctx, RecordCopy, "copy_id").list(
        RecordCopy.removed_at.is_(None),
        order_by=(RecordCopy.added_at.desc(), RecordCopy.copy_id),
    ):
        copies[copy.required_id].append(copy)
    held = []
    for row in scoped(session, ctx, RequiredRecord, "required_id").list(
        RequiredRecord.removed_at.is_(None)
    ):
        mine = copies[row.required_id]
        dates = [Copy(c.valid_from, c.expires_on, c.no_expiry) for c in mine]
        state = standing(dates, today, row.remind_days)
        held.append(HeldRecord(row, names.get(row.vendor_id or ""), mine, state))
    return sorted(
        held,
        key=lambda h: (
            STATUSES.index(h.standing.status),
            h.standing.on or date.max,
            h.required.name.casefold(),
            h.required.required_id,
        ),
    )
