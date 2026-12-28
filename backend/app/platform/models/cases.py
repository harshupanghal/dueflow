"""ORM tables: cases."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import CASE_STATES, Base, _in
from app.platform.models.gst import GstColumns


class Buyer(GstColumns, Base):
    __tablename__ = "buyer"
    buyer_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    name: Mapped[str] = mapped_column(String(160))
    __table_args__ = (
        UniqueConstraint("buyer_id", "workspace_id", name="uq_buyer_id_workspace"),
        Index("uq_buyer_workspace_lower_name", "workspace_id", text("lower(name)"), unique=True),
        CheckConstraint("length(name) between 1 and 160", name="ck_buyer_name_len"),
    )


class BuyerContact(Base):
    __tablename__ = "buyer_contact"
    contact_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    buyer_id: Mapped[str] = mapped_column(ForeignKey("buyer.buyer_id"))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(254))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("buyer_id", "email", name="uq_contact_buyer_email"),
        Index("ix_contact_workspace_buyer", "workspace_id", "buyer_id"),
    )


class Case(Base):
    __tablename__ = "case"
    case_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_number: Mapped[str] = mapped_column(String(20))
    buyer_id: Mapped[str] = mapped_column(String(36))
    po_reference: Mapped[str] = mapped_column(String(60))
    invoice_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    state: Mapped[str] = mapped_column(String(20), default="new")
    version: Mapped[int] = mapped_column(Integer, default=1)
    content_version: Mapped[int] = mapped_column(Integer, default=0)
    send_marker: Mapped[str] = mapped_column(String(10), default="none")
    send_marker_approval_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    send_marker_set_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    acceptance_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    deletion_status: Mapped[str] = mapped_column(String(10), default="none")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("workspace_id", "case_number", name="uq_case_workspace_number"),
        ForeignKeyConstraint(
            ["buyer_id", "workspace_id"],
            ["buyer.buyer_id", "buyer.workspace_id"],
            name="fk_case_buyer_same_workspace",
        ),
        CheckConstraint(_in("state", CASE_STATES), name="ck_case_state"),
        CheckConstraint(_in("send_marker", ("none", "pending", "unknown")), name="ck_case_marker"),
        CheckConstraint(_in("deletion_status", ("none", "deleting")), name="ck_case_deletion"),
        CheckConstraint("version >= 1 and content_version >= 0", name="ck_case_versions"),
        CheckConstraint(
            "send_marker = 'none' or state = 'awaiting-approval'", name="ck_case_marker_state"
        ),
        CheckConstraint(
            "send_marker = 'none' or (send_marker_approval_id is not null and send_marker_set_at is not null)",
            name="ck_case_marker_refs",
        ),
        Index("ix_case_workspace_created", "workspace_id", "created_at", "case_id"),
        Index("ix_case_workspace_state", "workspace_id", "state"),
    )


class TimelineEvent(Base):
    __tablename__ = "timeline_event"
    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    event_type: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str] = mapped_column(String(200))
    __table_args__ = (
        CheckConstraint(
            _in(
                "event_type",
                (
                    "case-created",
                    "document-added",
                    "extraction",
                    "value-confirmed",
                    "checks-run",
                    "draft",
                    "approval-requested",
                    "approved",
                    "rejected",
                    "sent",
                    "send-failed",
                    "send-unknown",
                    "state-change",
                    "reply",
                    "classification",
                    "exception",
                    "adjustment",
                ),
            ),
            name="ck_timeline_type",
        ),
        Index("ix_timeline_workspace_case", "workspace_id", "case_id", "occurred_at"),
    )


class Document(Base):
    __tablename__ = "document"
    document_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    document_type: Mapped[str] = mapped_column(String(20))
    content_hash: Mapped[str] = mapped_column(String(64))
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(40), default="application/pdf")
    size_bytes: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Needed by Step 13: decrypt after key rotation (plan Assumptions).
    key_id: Mapped[str] = mapped_column(String(40))
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    __table_args__ = (
        UniqueConstraint("case_id", "content_hash", name="uq_document_case_hash"),
        UniqueConstraint("case_id", "document_type", name="uq_document_case_type"),
        CheckConstraint(
            _in(
                "document_type",
                ("po", "invoice", "delivery-evidence", "buyer-receipt", "buyer-email", "other"),
            ),
            name="ck_document_type",
        ),
        CheckConstraint(
            "mime_type in ('application/pdf', 'image/png', 'image/jpeg', 'text/plain', 'text/csv')",
            name="ck_document_mime",
        ),
        CheckConstraint("size_bytes between 1 and 10485760", name="ck_document_size"),
        CheckConstraint("page_count >= 1", name="ck_document_pages"),
        Index("ix_document_workspace_case", "workspace_id", "case_id"),
    )


class Job(Base):
    __tablename__ = "job"
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    kind: Mapped[str] = mapped_column(String(20), default="extraction")
    status: Mapped[str] = mapped_column(String(12), default="queued")
    failure_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Needed by Step 14: lease and guarded final commit (plan Assumptions, NFR5.7).
    worker_id: Mapped[str | None] = mapped_column(String(60), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    __table_args__ = (
        CheckConstraint("kind in ('extraction', 'reply-classification')", name="ck_job_kind"),
        CheckConstraint(
            _in("status", ("queued", "running", "succeeded", "failed", "cancelled")),
            name="ck_job_status",
        ),
        Index("ix_job_workspace_case", "workspace_id", "case_id"),
        Index("ix_job_status_created", "status", "created_at"),
    )
