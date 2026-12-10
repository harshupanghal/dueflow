"""A person's decision about which invoice and delivery line goes with a PO line (FR8.5)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models import Base


class LineMatch(Base):
    __tablename__ = "line_match"
    match_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    po_line_ref: Mapped[str] = mapped_column(String(40))
    invoice_line_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    delivery_line_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(10))
    version: Mapped[int] = mapped_column(Integer)
    decided_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("case_id", "po_line_ref", name="uq_line_match_po"),
        CheckConstraint("status in ('confirmed', 'no-match')", name="ck_line_match_status"),
    )
