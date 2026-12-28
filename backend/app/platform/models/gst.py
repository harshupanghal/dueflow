"""The GST number of a company, and what the GST register said about it when it was last asked."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

GST_STATUSES = ("active", "not-active", "not-found")


class GstColumns:
    gst_number: Mapped[str | None] = mapped_column(String(15), nullable=True)
    gst_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gst_legal_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    gst_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def gst_view(self) -> dict[str, Any] | None:
        if self.gst_number is None:
            return None
        checked = self.gst_checked_at
        return {
            "number": self.gst_number,
            "status": self.gst_status,
            "legalName": self.gst_legal_name,
            "checkedAt": checked.isoformat() if checked else None,
        }
