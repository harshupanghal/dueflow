"""Stock counts, production work lists and the hours of each work centre.

New tables only: nothing existing changes, so the downgrade drops them.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def _id(name: str, target: str | None = None, *, key: bool = False) -> list[Any]:
    column = sa.Column(name, sa.String(length=36), primary_key=key, nullable=False)
    return [column] if target is None else [column, sa.ForeignKeyConstraint([name], [target])]


def _import(table: str) -> None:
    op.create_table(
        table,
        *_id("list_id", key=True),
        *_id("workspace_id", "workspace.workspace_id"),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        *_id("added_by", "app_user.user_id"),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(f"ix_{table}_workspace_added", table, ["workspace_id", "added_at"])


def _rows(table: str, parent: str, *columns: Any) -> None:
    op.create_table(
        table,
        *_id("list_id", f"{parent}.list_id", key=True),
        sa.Column("file_row", sa.Integer(), primary_key=True, autoincrement=False),
        *_id("workspace_id", "workspace.workspace_id"),
        *columns,
    )


def upgrade() -> None:
    _import("stock_list")
    _rows(
        "stock_row",
        "stock_list",
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("unit", sa.String(length=20), nullable=True),
        sa.Column("location", sa.String(length=120), nullable=True),
        sa.Column("quantity", sa.Numeric(15, 3), nullable=False),
        sa.CheckConstraint("quantity >= 0", name="ck_stock_quantity"),
    )
    _import("work_list")
    _rows(
        "work_row",
        "work_list",
        sa.Column("order_reference", sa.String(length=60), nullable=False),
        sa.Column("buyer", sa.String(length=120), nullable=True),
        sa.Column("centre", sa.String(length=60), nullable=False),
        sa.Column("hours", sa.Numeric(15, 3), nullable=False),
        sa.CheckConstraint("hours >= 0", name="ck_work_hours"),
    )
    op.create_table(
        "work_centre",
        *_id("workspace_id", "workspace.workspace_id", key=True),
        sa.Column("centre_key", sa.String(length=180), primary_key=True),
        sa.Column("hours_per_day", sa.Numeric(15, 3), nullable=False),
        sa.Column("days_per_week", sa.Integer(), nullable=False),
        *_id("set_by", "app_user.user_id"),
        sa.Column("set_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "hours_per_day > 0 and days_per_week between 1 and 7", name="ck_work_centre_hours"
        ),
    )


def downgrade() -> None:
    for table in ("work_centre", "work_row", "work_list", "stock_row", "stock_list"):
        op.drop_table(table)
