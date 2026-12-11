"""ORM tables: approval."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType, _in


class Draft(Base):
    __tablename__ = "draft"
    draft_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    exception_ids: Mapped[list[str]] = mapped_column(JsonType)
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(10000))
    citations: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    attachment_document_ids: Mapped[list[str]] = mapped_column(JsonType)
    proposed_contact_id: Mapped[str | None] = mapped_column(
        ForeignKey("buyer_contact.contact_id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="draft")
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            _in("status", ("draft", "approval-requested", "approved", "rejected", "voided")),
            name="ck_draft_status",
        ),
        CheckConstraint("length(subject) between 1 and 200", name="ck_draft_subject"),
        CheckConstraint("length(body) between 1 and 10000", name="ck_draft_body"),
        CheckConstraint("version >= 1", name="ck_draft_version"),
        Index("ix_draft_workspace_case", "workspace_id", "case_id"),
    )


class ApprovalRequest(Base):
    __tablename__ = "approval_request"
    approval_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    draft_id: Mapped[str] = mapped_column(ForeignKey("draft.draft_id"))
    case_content_version: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    selected_contact_id: Mapped[str | None] = mapped_column(
        ForeignKey("buyer_contact.contact_id"), nullable=True
    )
    address_checked: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(12), default="requested")
    requested_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approve_body_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    __table_args__ = (
        CheckConstraint(
            _in("status", ("requested", "approved", "rejected", "voided")),
            name="ck_approval_status",
        ),
        CheckConstraint(
            "status <> 'approved' or (decided_by is not null and content_hash is not null "
            "and selected_contact_id is not null)",
            name="ck_approval_approved_complete",
        ),
        CheckConstraint(
            "status <> 'rejected' or reason is not null", name="ck_approval_rejected_reason"
        ),
        Index(
            "uq_approval_one_requested_per_draft",
            "draft_id",
            unique=True,
            postgresql_where=text("status = 'requested'"),
        ),
        Index("ix_approval_workspace_draft", "workspace_id", "draft_id"),
    )


class SendAttempt(Base):
    __tablename__ = "send_attempt"
    send_attempt_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    approval_id: Mapped[str] = mapped_column(
        ForeignKey("approval_request.approval_id"), unique=True
    )
    recipient_address: Mapped[str] = mapped_column(String(254))
    status: Mapped[str] = mapped_column(String(10), default="pending")
    provider_message_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            _in("status", ("pending", "sent", "failed", "unknown")), name="ck_attempt_status"
        ),
        Index("ix_attempt_workspace_case", "workspace_id", "case_id"),
    )
