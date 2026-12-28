"""ORM table: an account outside DueFlow that an Owner connected, with its keys encrypted."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, _in

CONNECTION_KINDS = ("zoho", "razorpay", "gst-check", "mailbox", "tally")


class Connection(Base):
    __tablename__ = "connection"
    connection_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    kind: Mapped[str] = mapped_column(String(20))
    label: Mapped[str] = mapped_column(String(160))  # which account it is, in words; never a key
    # The keys as AES-256-GCM ciphertext. They are never sent back, logged or audited.
    secret: Mapped[bytes] = mapped_column(LargeBinary)
    key_id: Mapped[str] = mapped_column(String(40))
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_problem: Mapped[str | None] = mapped_column(String(300), nullable=True)
    __table_args__ = (
        UniqueConstraint("workspace_id", "kind", name="uq_connection_workspace_kind"),
        CheckConstraint(_in("kind", CONNECTION_KINDS), name="ck_connection_kind"),
    )


class TallyDelivery(Base):
    """What the program beside Tally sent last, one for stock and one for orders, until used."""

    __tablename__ = "tally_delivery"
    delivery_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    connection_id: Mapped[str] = mapped_column(
        ForeignKey("connection.connection_id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(10))
    data: Mapped[bytes] = mapped_column(LargeBinary)  # AES-256-GCM ciphertext
    key_id: Mapped[str] = mapped_column(String(40))
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    row_count: Mapped[int] = mapped_column(Integer)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("workspace_id", "kind", name="uq_tally_delivery_workspace_kind"),
        CheckConstraint("kind in ('stock', 'orders')", name="ck_tally_delivery_kind"),
    )
