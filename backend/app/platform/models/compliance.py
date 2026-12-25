"""ORM tables: records the workspace says it must hold, their copies, and which documents a case needs.

What is required is stated by a person; DueFlow knows no legal requirement. A copy's dates and
number are typed from the file it stores. A removed record or copy keeps its row, with who and when;
its file is deleted.
"""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType

_LIVE = text("removed_at is null")
_REMOVED_BY_PERSON = "(removed_at is null) = (removed_by is null)"


class RequiredRecord(Base):
    __tablename__ = "required_record"
    required_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendor.vendor_id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    remind_days: Mapped[int] = mapped_column(Integer)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint("remind_days between 1 and 365", name="ck_required_remind_days"),
        CheckConstraint(_REMOVED_BY_PERSON, name="ck_required_removed_by_person"),
        Index(
            "uq_required_live_name", "workspace_id", text("coalesce(vendor_id, '')"),
            text("lower(name)"), unique=True, postgresql_where=_LIVE,
        ),
    )  # fmt: skip


class RecordCopy(Base):
    __tablename__ = "record_copy"
    copy_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    required_id: Mapped[str] = mapped_column(ForeignKey("required_record.required_id"))
    number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    no_expiry: Mapped[bool] = mapped_column(Boolean)
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(40))
    content_hash: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    key_id: Mapped[str] = mapped_column(String(40))
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            "expires_on is null or (not no_expiry and (valid_from is null or expires_on >= valid_from))",
            name="ck_copy_dates",
        ),
        CheckConstraint(_REMOVED_BY_PERSON, name="ck_copy_removed_by_person"),
        Index(
            "uq_copy_live_file", "required_id", "content_hash",
            unique=True, postgresql_where=_LIVE,
        ),
        Index("ix_copy_workspace_required", "workspace_id", "required_id"),
    )  # fmt: skip


class CaseDocumentChoice(Base):
    """The documents a person said every case should hold; no row means nobody chose."""

    __tablename__ = "case_document_choice"
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspace.workspace_id"), primary_key=True
    )
    document_types: Mapped[list[str]] = mapped_column(JsonType)
    set_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
