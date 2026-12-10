"""The buyer reply table (C2 saveReply), kept apart from ``models.py``."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models import Base

REPLY_CLASSES = ("correction-request", "partial-acceptance", "objection", "acceptance", "other")
REPLY_STATUSES = ("none", "proposed", "confirmed", "unavailable")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} in ({', '.join(repr(v) for v in values)})"


class Reply(Base):
    __tablename__ = "reply"
    reply_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    text: Mapped[str] = mapped_column(Text)
    classification: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="none")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            f"classification is null or {_one_of('classification', REPLY_CLASSES)}",
            name="ck_reply_classification",
        ),
        CheckConstraint(_one_of("status", REPLY_STATUSES), name="ck_reply_status"),
        Index("ix_reply_workspace_case", "workspace_id", "case_id"),
    )
