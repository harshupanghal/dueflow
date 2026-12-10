"""Remove a case's stored files and document rows."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.documents.store import DocumentStore
from app.platform.models import Document


def purge_files(session: Session, store: DocumentStore, workspace_id: str, case_id: str) -> None:
    """Delete the files first: if anything later fails, the rows still say which files to retry."""
    stmt = select(Document.storage_key).where(
        Document.workspace_id == workspace_id, Document.case_id == case_id
    )
    for storage_key in session.execute(stmt).scalars():
        store.delete(storage_key)


def purge_case(session: Session, workspace_id: str, case_id: str) -> None:
    session.execute(
        delete(Document).where(Document.workspace_id == workspace_id, Document.case_id == case_id)
    )
