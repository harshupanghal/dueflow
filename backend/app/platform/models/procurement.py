"""ORM tables: procurement (supplier quotations and the purchase orders placed on them).

This is the buying side: it has no link to ``Case``, which is about what the workspace sells.
Lines of a quotation and of an order have the same columns, so they share one table. Lines never
change once stored; a wrong file is removed (kept, with who and when) and uploaded again.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base
from app.platform.models.gst import GstColumns

_LIVE = text("removed_at is null")


class Vendor(GstColumns, Base):
    __tablename__ = "vendor"
    vendor_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    name: Mapped[str] = mapped_column(String(160))
    __table_args__ = (
        Index("uq_vendor_workspace_lower_name", "workspace_id", text("lower(name)"), unique=True),
    )


class Purchase(Base):
    """Something the workspace wants to buy; its quotations are compared with each other."""

    __tablename__ = "purchase"
    purchase_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    title: Mapped[str] = mapped_column(String(160))
    created_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_purchase_workspace_created", "workspace_id", "created_at"),)


class Quotation(Base):
    __tablename__ = "quotation"
    quotation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    purchase_id: Mapped[str] = mapped_column(ForeignKey("purchase.purchase_id"))
    vendor_id: Mapped[str] = mapped_column(ForeignKey("vendor.vendor_id"))
    reference: Mapped[str] = mapped_column(String(60))
    quoted_on: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    delivery_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    freight: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_hash: Mapped[str] = mapped_column(String(64))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint("valid_until is null or valid_until >= quoted_on", name="ck_quote_dates"),
        CheckConstraint("delivery_days is null or delivery_days >= 0", name="ck_quote_delivery"),
        CheckConstraint("freight is null or freight >= 0", name="ck_quote_freight"),
        CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_quote_removed_by_person"
        ),
        Index(
            "uq_quote_live_vendor", "purchase_id", "vendor_id", unique=True, postgresql_where=_LIVE
        ),
        Index("ix_quote_workspace_purchase", "workspace_id", "purchase_id"),
    )


class PurchaseOrder(Base):
    """The workspace's own purchase order, checked against the quotation it was placed on."""

    __tablename__ = "purchase_order"
    order_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    quotation_id: Mapped[str] = mapped_column(ForeignKey("quotation.quotation_id"))
    reference: Mapped[str] = mapped_column(String(60))
    ordered_on: Mapped[date] = mapped_column(Date)
    original_name: Mapped[str] = mapped_column(String(255))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_order_removed_by_person"
        ),
        Index(
            "uq_order_live_reference", "workspace_id", text("lower(reference)"),
            unique=True, postgresql_where=_LIVE,
        ),
        Index("ix_order_workspace_quotation", "workspace_id", "quotation_id"),
    )  # fmt: skip


class OrderReceipt(Base):
    """Goods that arrived against an order, as a person recorded them; an order may have several."""

    __tablename__ = "order_receipt"
    receipt_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    order_id: Mapped[str] = mapped_column(ForeignKey("purchase_order.order_id"))
    received_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(60), nullable=True)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_receipt_removed_by_person"
        ),
        Index("ix_receipt_workspace_order", "workspace_id", "order_id"),
    )


class OrderReceiptLine(Base):
    __tablename__ = "order_receipt_line"
    receipt_id: Mapped[str] = mapped_column(
        ForeignKey("order_receipt.receipt_id"), primary_key=True
    )
    line_id: Mapped[str] = mapped_column(ForeignKey("procurement_line.line_id"), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_receipt_quantity"),)


class ProcurementLine(Base):
    __tablename__ = "procurement_line"
    line_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    quotation_id: Mapped[str | None] = mapped_column(
        ForeignKey("quotation.quotation_id"), nullable=True
    )
    order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_order.order_id"), nullable=True
    )
    file_row: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4))
    tax_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    raw_row: Mapped[str] = mapped_column(String(500))
    __table_args__ = (
        CheckConstraint("(quotation_id is null) <> (order_id is null)", name="ck_line_one_owner"),
        CheckConstraint("quantity > 0 and unit_price > 0", name="ck_line_positive"),
        CheckConstraint("tax_rate is null or tax_rate between 0 and 100", name="ck_line_tax"),
        Index("ix_line_workspace_quotation", "workspace_id", "quotation_id"),
        Index("ix_line_workspace_order", "workspace_id", "order_id"),
    )
