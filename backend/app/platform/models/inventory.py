"""ORM tables: stock counts, production work lists and the hours of each work centre.

A count or list is what a person imported on a day; the latest one counts and earlier ones stay as
the record of what was believed then. Work rows name an order in the buyer's words; which customer
order that is gets worked out on every read, so no row points to one.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base


class StockList(Base):
    __tablename__ = "stock_list"
    list_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    as_of: Mapped[date] = mapped_column(Date)
    original_name: Mapped[str] = mapped_column(String(255))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_stock_list_workspace_added", "workspace_id", "added_at"),)


class StockRow(Base):
    __tablename__ = "stock_row"
    list_id: Mapped[str] = mapped_column(ForeignKey("stock_list.list_id"), primary_key=True)
    file_row: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    code: Mapped[str] = mapped_column(String(60))
    description: Mapped[str | None] = mapped_column(String(200), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    __table_args__ = (CheckConstraint("quantity >= 0", name="ck_stock_quantity"),)


class WorkList(Base):
    __tablename__ = "work_list"
    list_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    as_of: Mapped[date] = mapped_column(Date)
    original_name: Mapped[str] = mapped_column(String(255))
    added_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (Index("ix_work_list_workspace_added", "workspace_id", "added_at"),)


class WorkRow(Base):
    """Hours still to work for one order at one work centre, as the export says."""

    __tablename__ = "work_row"
    list_id: Mapped[str] = mapped_column(ForeignKey("work_list.list_id"), primary_key=True)
    file_row: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    order_reference: Mapped[str] = mapped_column(String(60))
    buyer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    centre: Mapped[str] = mapped_column(String(60))
    hours: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    __table_args__ = (CheckConstraint("hours >= 0", name="ck_work_hours"),)


class WorkCentre(Base):
    """The hours a person said a work centre works; no row means nobody said."""

    __tablename__ = "work_centre"
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspace.workspace_id"), primary_key=True
    )
    centre_key: Mapped[str] = mapped_column(String(180), primary_key=True)
    hours_per_day: Mapped[Decimal] = mapped_column(Numeric(15, 3))
    days_per_week: Mapped[int] = mapped_column(Integer)
    set_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "hours_per_day > 0 and days_per_week between 1 and 7", name="ck_work_centre_hours"
        ),
    )
