"""The deletion record: what was deleted, by whom and why, and nothing from the documents (FR13.3)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models import Base


class DeletionRecord(Base):
    __tablename__ = "deletion_record"
    deletion_record_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(String(36))  # no foreign key: the case is gone
    deleted_by: Mapped[str] = mapped_column(String(36))
    reason: Mapped[str] = mapped_column(String(10))
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("case_id", name="uq_deletion_record_case"),
        CheckConstraint("reason in ('manual', 'automatic')", name="ck_deletion_reason"),
    )
