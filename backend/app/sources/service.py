"""Link a sheet, read it again, take it off. What it holds goes through the same import as a file.

A sheet is read when somebody asks, or once a day when an Owner turned that on (``daily.py``). If it
says the same as last time, nothing is imported, so an old count does not look new. A reading that
fails changes nothing but its own line.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.inventory import imports
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, conflict, validation_failed
from app.platform.models import DataSource
from app.rules.dates import india_today
from app.sources import fetch
from app.sources.links import SourceError, host_of

HOUR = 60 * 60
READS_PER_HOUR = 30
MOST = 20
IMPORTERS: dict[str, Callable[..., str]] = {
    "stock": imports.import_stock,
    "work": imports.import_work,
}


def _clean(name: str) -> str:
    name = " ".join(name.split())
    if not 1 <= len(name) <= 80:
        raise validation_failed("name", "Enter a name of 1 to 80 characters.")
    return name


def _import(
    session: Session,
    ctx: WorkspaceContext,
    kind: str,
    name: str,
    data: bytes,
    now: Clock,
    linked_by: str | None = None,
) -> str:
    today = india_today(now()).isoformat()  # a live sheet is counted as of the day it is read
    return IMPORTERS[kind](session, ctx, filename=name, data=data, as_of=today, now=now,
                           on_behalf_of=linked_by)  # fmt: skip


def _in_use(session: Session, ctx: WorkspaceContext, kind: str) -> str | None:
    latest = imports.latest_stock if kind == "stock" else imports.latest_work
    found = latest(session, ctx)
    return found.source.list_id if found else None


def _view(row: DataSource) -> dict[str, Any]:
    return {
        "sourceId": row.source_id,
        "name": row.name,
        "kind": row.kind,
        "host": host_of(row.url),
        "lastReadAt": row.last_read_at,
        "lastOutcome": row.last_outcome,
        "lastDetail": row.last_detail,
        "daily": row.daily,
    }


def listing(session: Session, ctx: WorkspaceContext) -> dict[str, Any]:
    rows = scoped(session, ctx, DataSource, "source_id").list(
        order_by=(DataSource.added_at, DataSource.source_id)
    )
    return {"sources": [_view(r) for r in rows]}


def add(
    db: Database, ctx: WorkspaceContext, name: str, kind: str, link: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    """Only a sheet that can be read and imported is kept."""
    name = _clean(name)
    rate_limit.enforce(db, f"source:workspace:{ctx.workspace_id}", READS_PER_HOUR, HOUR, now)
    try:
        data = fetch.read(link)
    except SourceError as exc:
        raise validation_failed("url", str(exc)) from exc
    with db.begin() as session:
        if len(scoped(session, ctx, DataSource, "source_id").list()) >= MOST:
            raise conflict("too_many", f"A workspace can have {MOST} data sources.")
        try:
            list_id = _import(session, ctx, kind, name, data, now)
        except AppError as exc:  # the person gave a link, not a file
            raise validation_failed("url", exc.message) from exc
        row = DataSource(
            source_id=new_id(),
            workspace_id=ctx.workspace_id,
            name=name,
            kind=kind,
            url=link.strip(),
            added_by=ctx.user_id or "",
            added_at=now(),
            last_read_at=now(),
            last_outcome="imported",
            last_hash=hashlib.sha256(data).hexdigest(),
            last_list_id=list_id,
        )
        session.add(row)
        session.flush()
        record(session, ctx, "source-added", ref=("data_source", row.source_id), now=now)
        return listing(session, ctx)


def refresh(
    db: Database, ctx: WorkspaceContext, source_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    with db.begin() as session:
        scoped(session, ctx, DataSource, "source_id").require(source_id, what="The source")
    rate_limit.enforce(db, f"source:workspace:{ctx.workspace_id}", READS_PER_HOUR, HOUR, now)
    return read_now(db, ctx, source_id, now=now)


def read_now(
    db: Database, ctx: WorkspaceContext, source_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    with db.begin() as session:
        row = scoped(session, ctx, DataSource, "source_id").require(source_id, what="The source")
        link = row.url
    try:
        data = fetch.read(link)
        problem = None
    except SourceError as exc:
        data, problem = b"", str(exc)
    if problem is None:
        try:
            with db.begin() as session:
                _take(session, ctx, source_id, data, now)
        except AppError as exc:
            if exc.code != "validation_failed":
                raise
            problem = exc.message
    with db.begin() as session:
        if problem is not None:
            row = _locked(session, ctx, source_id)
            row.last_outcome, row.last_detail = "failed", problem[:300]
            row.last_read_at = now()
            session.flush()
            ref = ("data_source", source_id)
            record(session, ctx, "source-read", outcome="failed", ref=ref, now=now)
        return listing(session, ctx)


def _locked(session: Session, ctx: WorkspaceContext, source_id: str) -> DataSource:
    row = scoped(session, ctx, DataSource, "source_id").require(source_id, what="The source")
    session.refresh(row, with_for_update=True)
    return row


def _take(session: Session, ctx: WorkspaceContext, source_id: str, data: bytes, now: Clock) -> None:
    row = _locked(session, ctx, source_id)
    digest = hashlib.sha256(data).hexdigest()
    if digest == row.last_hash and _in_use(session, ctx, row.kind) == row.last_list_id:
        row.last_outcome = "unchanged"
    else:
        row.last_list_id = _import(session, ctx, row.kind, row.name, data, now, row.added_by)
        row.last_hash, row.last_outcome = digest, "imported"
    row.last_detail, row.last_read_at = None, now()
    session.flush()
    record(session, ctx, "source-read", ref=("data_source", source_id), now=now)


def set_daily(
    db: Database, ctx: WorkspaceContext, source_id: str, daily: bool, *, now: Clock = utc_now
) -> dict[str, Any]:
    with db.begin() as session:
        row = _locked(session, ctx, source_id)
        if row.daily != daily:
            row.daily = daily
            session.flush()
            record(session, ctx, "source-daily-set", ref=("data_source", source_id), now=now)
        return listing(session, ctx)


def remove(
    db: Database, ctx: WorkspaceContext, source_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    """The link goes; what was imported from it stays."""
    with db.begin() as session:
        session.delete(_locked(session, ctx, source_id))
        session.flush()
        record(session, ctx, "source-removed", ref=("data_source", source_id), now=now)
        return listing(session, ctx)
