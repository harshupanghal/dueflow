"""ORM tables: the company's own documents and the passages their text is searched by.

Only a document an Owner approved is searched. A newer approved one of the same title replaces it;
the old one is kept but no longer searched. A removed document keeps its row, with who and when;
its file and its passages are deleted.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType, _in

DOCUMENT_KINDS = ("policy", "procedure", "other")
AUDIENCES = ("everyone", "owners")


class CompanyDocument(Base):
    __tablename__ = "company_document"
    document_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(20))
    audience: Mapped[str] = mapped_column(String(20))
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(40))
    page_count: Mapped[int] = mapped_column(Integer)
    unread_pages: Mapped[list[int]] = mapped_column(JsonType)
    content_hash: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200), unique=True)
    key_id: Mapped[str] = mapped_column(String(40))
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    approved_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(_in("kind", DOCUMENT_KINDS), name="ck_company_document_kind"),
        CheckConstraint(_in("audience", AUDIENCES), name="ck_company_document_audience"),
        CheckConstraint(
            "(approved_at is null) = (approved_by is null)", name="ck_company_document_approved_by_person"
        ),
        CheckConstraint(
            "replaced_at is null or approved_at is not null", name="ck_company_document_replaced"
        ),
        CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_company_document_removed_by_person"
        ),
        Index(
            "uq_company_document_in_force", "workspace_id", text("lower(title)"), unique=True,
            postgresql_where=text(
                "approved_at is not null and replaced_at is null and removed_at is null"
            ),
        ),
        Index(
            "uq_company_document_live_file", "workspace_id", "content_hash", unique=True,
            postgresql_where=text("replaced_at is null and removed_at is null"),
        ),
    )  # fmt: skip


class DocumentPassage(Base):
    """A few lines of one page, as read, with the search terms in them (``knowledge/words.py``)."""

    __tablename__ = "document_passage"
    passage_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    document_id: Mapped[str] = mapped_column(ForeignKey("company_document.document_id"))
    page: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    terms: Mapped[list[str]] = mapped_column(ARRAY(Text))
    __table_args__ = (
        Index("uq_passage_place", "document_id", "page", "position", unique=True),
        Index("ix_passage_terms", "terms", postgresql_using="gin"),
        Index("ix_passage_workspace", "workspace_id"),
    )
