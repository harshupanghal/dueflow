"""ORM tables: customer orders, their planned steps, dispatches, material lists and supplies.

A customer order is what a buyer ordered from the workspace, before and beside the invoice ``Case``.
It names the same buyer and purchase-order number, and that is how the two are shown together; no
row points from one to the other. Order lines never change once stored.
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

from app.platform.models.base import Base, _in

_LIVE = text("removed_at is null")
_REMOVED_BY_PERSON = "(removed_at is null) = (removed_by is null)"


class SalesOrder(Base):
    __tablename__ = "sales_order"
    sales_order_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    buyer_id: Mapped[str] = mapped_column(ForeignKey("buyer.buyer_id"))
    reference: Mapped[str] = mapped_column(String(60))
    ordered_on: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    assignee_id: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    original_name: Mapped[str] = mapped_column(String(255))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint("due_on is null or due_on >= ordered_on", name="ck_sales_order_dates"),
        CheckConstraint(_REMOVED_BY_PERSON, name="ck_sales_order_removed_by_person"),
        Index(
            "uq_sales_order_live_reference", "workspace_id", "buyer_id", text("lower(reference)"),
            unique=True, postgresql_where=_LIVE,
        ),
    )  # fmt: skip


class SalesOrderLine(Base):
    __tablename__ = "sales_order_line"
    line_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    sales_order_id: Mapped[str] = mapped_column(ForeignKey("sales_order.sales_order_id"))
    file_row: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    raw_row: Mapped[str] = mapped_column(String(500))
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sales_line_quantity"),
        Index("ix_sales_line_workspace_order", "workspace_id", "sales_order_id"),
    )


class OrderMilestone(Base):
    __tablename__ = "order_milestone"
    sales_order_id: Mapped[str] = mapped_column(
        ForeignKey("sales_order.sales_order_id"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    done_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    __table_args__ = (
        CheckConstraint(
            _in("kind", ("material-ready", "production-done", "inspection-done")),
            name="ck_milestone_kind",
        ),
    )


class OrderDispatch(Base):
    """Goods sent to the buyer, and when they arrived if that was recorded."""

    __tablename__ = "order_dispatch"
    dispatch_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    sales_order_id: Mapped[str] = mapped_column(ForeignKey("sales_order.sales_order_id"))
    dispatched_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(60), nullable=True)
    delivered_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    proof_reference: Mapped[str | None] = mapped_column(String(60), nullable=True)
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            "delivered_on is null or delivered_on >= dispatched_on", name="ck_dispatch_dates"
        ),
        CheckConstraint(
            "proof_reference is null or delivered_on is not null", name="ck_dispatch_proof"
        ),
        CheckConstraint(_REMOVED_BY_PERSON, name="ck_dispatch_removed_by_person"),
        Index("ix_dispatch_workspace_order", "workspace_id", "sales_order_id"),
    )


class OrderDispatchLine(Base):
    __tablename__ = "order_dispatch_line"
    dispatch_id: Mapped[str] = mapped_column(
        ForeignKey("order_dispatch.dispatch_id"), primary_key=True
    )
    line_id: Mapped[str] = mapped_column(ForeignKey("sales_order_line.line_id"), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_dispatch_quantity"),)


class MaterialList(Base):
    """An imported statement of material needed and available; the latest one counts."""

    __tablename__ = "material_list"
    list_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    sales_order_id: Mapped[str] = mapped_column(ForeignKey("sales_order.sales_order_id"))
    as_of: Mapped[date] = mapped_column(Date)
    original_name: Mapped[str] = mapped_column(String(255))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_material_workspace_order", "workspace_id", "sales_order_id"),)


class MaterialLine(Base):
    __tablename__ = "material_line"
    list_id: Mapped[str] = mapped_column(ForeignKey("material_list.list_id"), primary_key=True)
    file_row: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    code: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    needed: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    available: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    __table_args__ = (
        CheckConstraint("needed > 0 and available >= 0", name="ck_material_quantities"),
    )


class OrderSupply(Base):
    """A purchase order this customer order waits for, linked by a person."""

    __tablename__ = "order_supply"
    sales_order_id: Mapped[str] = mapped_column(
        ForeignKey("sales_order.sales_order_id"), primary_key=True
    )
    purchase_order_id: Mapped[str] = mapped_column(
        ForeignKey("purchase_order.order_id"), primary_key=True
    )
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
