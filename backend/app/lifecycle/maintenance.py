"""Periodic work, one workspace at a time: deleted workspaces, retention, and sends that never reported back."""

from __future__ import annotations

from sqlalchemy import select

from app.case import service as case_service
from app.delivery import attempts
from app.documents.store import DocumentStore
from app.lifecycle import erase, retention
from app.platform.context import Clock, system_context, utc_now
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.logging import log_error
from app.platform.models import Workspace

PENDING_LIMIT_MINUTES = 10


def run_maintenance(db: Database, store: DocumentStore, *, now: Clock = utc_now) -> None:
    erase.erase_due(db, store, now=now)
    with db.begin() as session:
        workspaces = list(
            session.execute(
                select(Workspace.workspace_id).where(Workspace.closed_at.is_(None))
            ).scalars()
        )
    for workspace_id in workspaces:
        ctx = system_context(workspace_id)
        with db.begin() as session:
            stale = case_service.list_stale_markers(
                session, workspace_id, PENDING_LIMIT_MINUTES, now=now
            )
        for marker in stale:
            try:
                with db.begin() as session:
                    case_service.record_send_outcome(
                        session, ctx, marker.case_id, marker.approval_id, "unknown", now=now
                    )
                    attempts.settle(session, workspace_id, marker.approval_id, "unknown")
            except AppError:  # the outcome arrived in the meantime
                continue
        with db.begin() as session:
            due = case_service.list_deletions_due(session, workspace_id, now=now)
        for case_id in due:
            try:
                with db.begin() as session:
                    case_service.begin_deletion(session, ctx, case_id, now=now)
                retention.purge(db, store, ctx, case_id, "automatic", now=now)
            except Exception:  # noqa: BLE001 - one failed case must not stop the others; retried next run
                log_error("case_deletion_failed", case_id=case_id, error_kind="purge_failed")
