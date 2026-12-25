"""Delete a case and everything under it, once, in a resumable way (FR13, C5)."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.approval import purge as approval_purge
from app.case import service as case_service
from app.delivery import purge as delivery_purge
from app.documents import purge as documents_purge
from app.documents.store import DocumentStore
from app.exceptions import purge as exceptions_purge
from app.extraction import purge as extraction_purge
from app.payments import purge as payments_purge
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.logging import log_event
from app.platform.models import Job
from app.platform.retention_models import DeletionRecord
from app.rules import purge as rules_purge
from app.values import purge as values_purge

# Rows go in the order the foreign keys require.
_PURGE_ORDER = (
    delivery_purge,
    approval_purge,
    exceptions_purge,
    rules_purge,
    values_purge,
    extraction_purge,
    documents_purge,
    payments_purge,
)


def _record_once(
    session: Session, ctx: WorkspaceContext, case_id: str, reason: str, now: Clock
) -> None:
    existing = select(DeletionRecord).where(DeletionRecord.case_id == case_id)
    if session.execute(existing).first() is None:
        session.add(
            DeletionRecord(
                deletion_record_id=new_id(),
                workspace_id=ctx.workspace_id,
                case_id=case_id,
                deleted_by=ctx.user_id or "retention",
                reason=reason,
                deleted_at=now(),
            )
        )


def purge(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    case_id: str,
    reason: str,
    *,
    now: Clock = utc_now,
) -> None:
    """Second half of a deletion: the case is already marked ``deleting``."""
    with db.begin() as session:
        documents_purge.purge_files(session, store, ctx.workspace_id, case_id)
        for component in _PURGE_ORDER:
            component.purge_case(session, ctx.workspace_id, case_id)
        session.execute(
            delete(Job).where(Job.workspace_id == ctx.workspace_id, Job.case_id == case_id)
        )
        case_service.finish_deletion(session, ctx, case_id)
        _record_once(session, ctx, case_id, reason, now)
    log_event("case_deleted", case_id=case_id)
