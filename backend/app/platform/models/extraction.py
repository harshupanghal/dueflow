"""ORM tables: extraction."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, _in


class ExtractionRun(Base):
    __tablename__ = "extraction_run"
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("document.document_id"))
    job_id: Mapped[str] = mapped_column(ForeignKey("job.job_id"))
    schema_version: Mapped[str] = mapped_column(String(10), default="1")
    status: Mapped[str] = mapped_column(String(12), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    calls: Mapped[int] = mapped_column(Integer, default=0)
    tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    __table_args__ = (
        CheckConstraint("schema_version = '1'", name="ck_run_schema"),
        CheckConstraint(_in("status", ("running", "succeeded", "failed")), name="ck_run_status"),
        CheckConstraint("calls >= 0 and tokens >= 0", name="ck_run_counts"),
        Index("ix_run_workspace_case", "workspace_id", "case_id"),
    )


class ExtractedValue(Base):
    __tablename__ = "extracted_value"
    extracted_value_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("extraction_run.run_id"))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    field_key: Mapped[str] = mapped_column(String(120))
    raw_value: Mapped[str | None] = mapped_column(String(60), nullable=True)
    source_document_id: Mapped[str] = mapped_column(ForeignKey("document.document_id"))
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    location: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quoted_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    status: Mapped[str] = mapped_column(String(12))
    __table_args__ = (
        CheckConstraint(_in("status", ("proposed", "unresolved")), name="ck_extracted_status"),
        CheckConstraint(
            "status = 'unresolved' or (page is not null and quoted_text is not null and raw_value is not null)",
            name="ck_extracted_source_required",
        ),
        CheckConstraint(
            "confidence is null or (confidence >= 0 and confidence <= 1)", name="ck_extracted_conf"
        ),
        Index("ix_extracted_workspace_run", "workspace_id", "run_id"),
    )


class ConfirmedValue(Base):
    __tablename__ = "confirmed_value"
    confirmed_value_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    field_key: Mapped[str] = mapped_column(String(120))
    extracted_value_id: Mapped[str | None] = mapped_column(
        ForeignKey("extracted_value.extracted_value_id"), nullable=True
    )
    money_affecting: Mapped[bool] = mapped_column(Boolean)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    original_value: Mapped[str | None] = mapped_column(String(60), nullable=True)
    current_value: Mapped[str | None] = mapped_column(String(60), nullable=True)
    status: Mapped[str] = mapped_column(String(12))
    version: Mapped[int] = mapped_column(Integer, default=1)
    confirmed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("case_id", "field_key", name="uq_confirmed_case_field"),
        CheckConstraint(
            _in("status", ("unconfirmed", "confirmed", "corrected", "unresolved")),
            name="ck_confirmed_status",
        ),
        CheckConstraint("version >= 1", name="ck_confirmed_version"),
        CheckConstraint(
            "status not in ('confirmed', 'corrected') or (current_value is not null and "
            "confirmed_by is not null and confirmed_at is not null)",
            name="ck_confirmed_has_actor",
        ),
        CheckConstraint(
            "status <> 'unconfirmed' or current_value is not null", name="ck_unconfirmed_has_value"
        ),
        CheckConstraint(
            "status <> 'unresolved' or current_value is null", name="ck_unresolved_no_value"
        ),
        Index("ix_confirmed_workspace_case", "workspace_id", "case_id"),
    )


class ValueChange(Base):
    __tablename__ = "value_change"
    change_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    confirmed_value_id: Mapped[str] = mapped_column(
        ForeignKey("confirmed_value.confirmed_value_id")
    )
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    action: Mapped[str] = mapped_column(String(10))
    previous_value: Mapped[str | None] = mapped_column(String(60), nullable=True)
    new_value: Mapped[str] = mapped_column(String(60))
    actor_id: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(_in("action", ("confirm", "correct", "enter")), name="ck_change_action"),
        Index("ix_change_workspace_value", "workspace_id", "confirmed_value_id"),
    )
