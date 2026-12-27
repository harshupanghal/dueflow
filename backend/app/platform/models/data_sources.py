"""ORM table: a sheet outside DueFlow that a person linked, and how its last reading went."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, _in

SOURCE_KINDS = ("stock", "work")
SOURCE_OUTCOMES = ("imported", "unchanged", "failed")


class DataSource(Base):
    __tablename__ = "data_source"
    source_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(10))
    # Whoever has the link can open the sheet, so it is never sent back, logged or audited.
    url: Mapped[str] = mapped_column(Text)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_outcome: Mapped[str] = mapped_column(String(10))
    last_detail: Mapped[str | None] = mapped_column(String(300), nullable=True)
    last_hash: Mapped[str] = mapped_column(String(64))
    last_list_id: Mapped[str] = mapped_column(String(36))
    # Read once a day without anyone asking, because an Owner turned that on for this sheet.
    daily: Mapped[bool] = mapped_column(Boolean, server_default=false(), default=False)
    daily_tried_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    __table_args__ = (
        CheckConstraint(_in("kind", SOURCE_KINDS), name="ck_source_kind"),
        CheckConstraint(_in("last_outcome", SOURCE_OUTCOMES), name="ck_source_outcome"),
        Index("ix_data_source_workspace", "workspace_id"),
    )
