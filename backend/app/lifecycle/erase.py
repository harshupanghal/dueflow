"""Erase a workspace seven days after its Owner deleted it: its files first, then every row.

The tables are not listed by hand. Every table that belongs to a workspace, directly or through the
row it hangs from, is found from the models, so a table added later is erased as well.
"""

from __future__ import annotations

from sqlalchemy import ColumnElement, Table, delete, or_, select, update
from sqlalchemy.orm import Session

from app.documents.store import DocumentStore
from app.identity.accounts import ERASED_AFTER
from app.platform import (  # noqa: F401 - these add their tables to the models
    invite_models,
    match_models,
    reply_models,
    reset_models,
    retention_models,
)
from app.platform.context import Clock, utc_now
from app.platform.db import Database
from app.platform.logging import log_error, log_event
from app.platform.models import Base, Workspace


def belongs(table: Table, workspace_id: str) -> ColumnElement[bool] | None:
    """The table's rows of the workspace; None for a table that no workspace owns."""
    if "workspace_id" in table.c:
        return table.c.workspace_id == workspace_id
    parents = []
    for key in table.foreign_keys:
        theirs = belongs(key.column.table, workspace_id)
        if theirs is not None:
            parents.append(key.parent.in_(select(key.column).where(theirs)))
    return or_(*parents) if parents else None


def _erase(session: Session, store: DocumentStore, workspace_id: str, now: Clock) -> bool:
    row = session.get(Workspace, workspace_id, with_for_update=True)
    if row is None or row.closed_at is None or row.closed_at + ERASED_AFTER > now():
        return False  # restored in the meantime
    # Files first: if anything later fails, the workspace is still there to be erased next time.
    for key, _ in list(store.entries()):
        if key.startswith(f"{workspace_id}/"):
            store.delete(key)
    session.execute(  # the one link from the workspace back to a person
        update(Workspace)
        .where(Workspace.workspace_id == workspace_id)
        .values(ai_processing_enabled=False, ai_consent_user_id=None)
    )
    for table in reversed(Base.metadata.sorted_tables):
        mine = belongs(table, workspace_id)
        if mine is not None:
            session.execute(delete(table).where(mine))
    return True


def erase_due(db: Database, store: DocumentStore, *, now: Clock = utc_now) -> None:
    with db.begin() as session:
        due = list(
            session.execute(
                select(Workspace.workspace_id).where(Workspace.closed_at <= now() - ERASED_AFTER)
            ).scalars()
        )
    for workspace_id in due:
        try:
            with db.begin() as session:
                erased = _erase(session, store, workspace_id, now)
            if erased:
                log_event("workspace_erased", workspace_id=workspace_id)
        except Exception:  # noqa: BLE001 - one failure must not stop the others; retried next run
            log_error(
                "workspace_erase_failed", workspace_id=workspace_id, error_kind="purge_failed"
            )
