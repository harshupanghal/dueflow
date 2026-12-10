"""SQLAlchemy models for every U1 table (entities.md) plus ``rate_counter`` (SD-4).

Enumerations are stored as text with check constraints so migrations stay simple. Every tenant-owned
table carries ``workspace_id`` and every tenant index leads with it.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonType = JSON().with_variant(JSONB(), "postgresql")

CASE_STATES = (
    "new",
    "documents-ready",
    "values-review",
    "ready-for-checks",
    "checks-complete",
    "awaiting-approval",
    "sent",
    "accepted",
    "closed",
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} in ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspace"
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    ai_processing_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    ai_consent_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("app_user.user_id", use_alter=True, name="fk_workspace_consent_user"),
        nullable=True,
    )
    ai_consent_notice_version: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ai_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Needed by Step 12: a per-workspace case number sequence without a race (plan Assumptions).
    next_case_seq: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    __table_args__ = (
        CheckConstraint(
            "ai_processing_enabled = false or (ai_consent_user_id is not null and "
            "ai_consent_notice_version is not null and ai_consent_at is not null)",
            name="ck_workspace_ai_consent",
        ),
        CheckConstraint("length(name) between 1 and 120", name="ck_workspace_name_len"),
    )


class AppUser(Base):
    __tablename__ = "app_user"
    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")
    status: Mapped[str] = mapped_column(String(20), default="unverified")
    sign_in_methods: Mapped[list[str]] = mapped_column(JsonType)
    password_hash: Mapped[str] = mapped_column(Text)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(_in("role", ("accounts-executive", "owner")), name="ck_user_role"),
        CheckConstraint(_in("status", ("unverified", "active", "removed")), name="ck_user_status"),
        CheckConstraint(
            "status = 'removed' or (status = 'active') = (email_verified_at is not null)",
            name="ck_user_active_iff_verified",
        ),
        CheckConstraint("email = lower(email)", name="ck_user_email_lower"),
        Index("ix_user_workspace", "workspace_id"),
    )


class VerificationToken(Base):
    __tablename__ = "verification_token"
    token_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Session(Base):
    """A signed-in browser session. ``session_id`` holds the SHA-256 of the cookie value (SD-2)."""

    __tablename__ = "session"
    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    csrf_token_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_session_user", "user_id"),)


class Buyer(Base):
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


class RuleSet(Base):
    __tablename__ = "rule_set"
    rule_set_version: Mapped[str] = mapped_column(String(40), primary_key=True)
    released_at: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(200))


class CheckRun(Base):
    __tablename__ = "check_run"
    check_run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    rule_set_version: Mapped[str] = mapped_column(ForeignKey("rule_set.rule_set_version"))
    case_content_version: Mapped[int] = mapped_column(Integer)
    inputs_hash: Mapped[str] = mapped_column(String(64))
    ran_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("case_content_version >= 0", name="ck_check_cv"),
        Index("ix_check_workspace_case", "workspace_id", "case_id", "ran_at"),
    )


RULE_IDS = (
    "PO_INVOICE_REFERENCE",
    "DATE_PO_VALIDITY",
    "PO_INVOICE_QUANTITY",
    "PO_INVOICE_UNIT_PRICE",
    "PO_INVOICE_LINE_TOTAL",
    "PO_INVOICE_TOTAL",
    "INVOICE_LINE_ARITHMETIC",
    "INVOICE_TOTAL_ARITHMETIC",
    "INVOICE_DELIVERY_QUANTITY",
    "INVOICE_RECEIPT_QUANTITY",
    "REVIEW_PARTIAL_DELIVERY",
    "REVIEW_PARTIAL_PAYMENT",
)


class CheckResult(Base):
    __tablename__ = "check_result"
    check_result_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    check_run_id: Mapped[str] = mapped_column(ForeignKey("check_run.check_run_id"))
    rule_id: Mapped[str] = mapped_column(String(40))
    line_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(String(20))
    compared_values: Mapped[dict[str, str]] = mapped_column(JsonType)
    missing_items: Mapped[list[str]] = mapped_column(JsonType)
    __table_args__ = (
        CheckConstraint(_in("rule_id", RULE_IDS), name="ck_result_rule"),
        CheckConstraint(
            _in("outcome", ("pass", "fail", "review", "cannot-determine")), name="ck_result_outcome"
        ),
        Index("ix_result_run", "check_run_id"),
    )


class CaseException(Base):
    __tablename__ = "case_exception"
    exception_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    check_result_id: Mapped[str] = mapped_column(
        ForeignKey("check_result.check_result_id"), unique=True
    )
    issue: Mapped[str] = mapped_column(String(200))
    compared_values: Mapped[dict[str, str]] = mapped_column(JsonType)
    unknowns: Mapped[list[str]] = mapped_column(JsonType)
    not_verified: Mapped[list[str]] = mapped_column(JsonType)
    likely_owner: Mapped[str] = mapped_column(String(80))
    next_step: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_exception_workspace_case", "workspace_id", "case_id"),)


class ExplanationStatement(Base):
    __tablename__ = "explanation_statement"
    statement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    exception_id: Mapped[str] = mapped_column(ForeignKey("case_exception.exception_id"))
    text: Mapped[str] = mapped_column(String(400))
    source_refs: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    __table_args__ = (
        CheckConstraint("jsonb_array_length(source_refs) >= 1", name="ck_statement_has_source"),
        Index("ix_statement_exception", "exception_id"),
    )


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


class AuditEntry(Base):
    __tablename__ = "audit_entry"
    audit_entry_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    action: Mapped[str] = mapped_column(String(40))
    case_id: Mapped[str | None] = mapped_column(String(36), nullable=True)  # outlives the case
    outcome: Mapped[str] = mapped_column(String(10))
    ref_entity_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ref_entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(_in("outcome", ("success", "refused", "failed")), name="ck_audit_outcome"),
        Index("ix_audit_workspace_time", "workspace_id", "occurred_at"),
    )


class RateCounter(Base):
    """Fixed-window counter for rate limits (SD-4). ``key_hash`` is a hash, never an email or address."""

    __tablename__ = "rate_counter"
    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(BigInteger, default=0)
