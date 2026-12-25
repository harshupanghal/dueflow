"""ORM tables: identity."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType, _in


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
    # Set while its Owner is deleting it: closed to everyone, erased 7 days later (lifecycle/erase.py).
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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
    """One person in one workspace. An address may have a row in several (``identity/accounts.py``)."""

    __tablename__ = "app_user"
    user_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[str] = mapped_column(String(20), default="owner")
    status: Mapped[str] = mapped_column(String(20), default="unverified")
    sign_in_methods: Mapped[list[str]] = mapped_column(JsonType)
    password_hash: Mapped[str] = mapped_column(Text)
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    display_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(_in("role", ("accounts-executive", "owner")), name="ck_user_role"),
        CheckConstraint(_in("status", ("unverified", "active", "removed")), name="ck_user_status"),
        CheckConstraint(
            "status = 'removed' or (status = 'active') = (email_verified_at is not null)",
            name="ck_user_active_iff_verified",
        ),
        CheckConstraint("email = lower(email)", name="ck_user_email_lower"),
        UniqueConstraint("workspace_id", "email", name="uq_user_workspace_email"),
        Index("ix_user_workspace", "workspace_id"),
        Index("ix_user_email", "email"),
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


class RateCounter(Base):
    """Fixed-window counter for rate limits (SD-4). ``key_hash`` is a hash, never an email or address."""

    __tablename__ = "rate_counter"
    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(BigInteger, default=0)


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
