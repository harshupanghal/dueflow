"""Customer orders with planned steps, dispatches, material lists and the supplies they wait for.

New tables only: nothing existing changes, so the downgrade drops them.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

_TABLES = (
    "order_supply",
    "material_line",
    "material_list",
    "order_dispatch_line",
    "order_dispatch",
    "order_milestone",
    "sales_order_line",
    "sales_order",
)
_REMOVED_BY_PERSON = "(removed_at is null) = (removed_by is null)"


def _id(name: str, target: str | None = None, *, key: bool = False, null: bool = False) -> list[Any]:
    column = sa.Column(name, sa.String(length=36), primary_key=key, nullable=null)
    return [column] if target is None else [column, sa.ForeignKeyConstraint([name], [target])]


def _workspace() -> list[Any]:
    return _id("workspace_id", "workspace.workspace_id")


def _added() -> list[Any]:
    return [
        *_id("added_by", "app_user.user_id"),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
    ]


def _removed() -> list[Any]:
    return [
        *_id("removed_by", "app_user.user_id", null=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
    ]


def _item() -> list[Any]:
    return [
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("unit", sa.String(length=20), nullable=True),
    ]


def upgrade() -> None:
    order = "sales_order.sales_order_id"
    op.create_table(
        "sales_order",
        *_id("sales_order_id", key=True),
        *_workspace(),
        *_id("buyer_id", "buyer.buyer_id"),
        sa.Column("reference", sa.String(length=60), nullable=False),
        sa.Column("ordered_on", sa.Date(), nullable=False),
        sa.Column("due_on", sa.Date(), nullable=True),
        *_id("assignee_id", "app_user.user_id", null=True),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        *_added(),
        *_removed(),
        sa.CheckConstraint("due_on is null or due_on >= ordered_on", name="ck_sales_order_dates"),
        sa.CheckConstraint(_REMOVED_BY_PERSON, name="ck_sales_order_removed_by_person"),
    )
    op.create_index(
        "uq_sales_order_live_reference", "sales_order",
        ["workspace_id", "buyer_id", sa.text("lower(reference)")],
        unique=True, postgresql_where=sa.text("removed_at is null"),
    )  # fmt: skip
    op.create_table(
        "sales_order_line",
        *_id("line_id", key=True),
        *_workspace(),
        *_id("sales_order_id", order),
        sa.Column("file_row", sa.Integer(), nullable=False),
        *_item(),
        sa.Column("quantity", sa.Numeric(15, 3), nullable=False),
        sa.Column("raw_row", sa.String(length=500), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_sales_line_quantity"),
    )
    op.create_index(
        "ix_sales_line_workspace_order", "sales_order_line", ["workspace_id", "sales_order_id"]
    )
    op.create_table(
        "order_milestone",
        *_id("sales_order_id", order, key=True),
        sa.Column("kind", sa.String(length=20), primary_key=True),
        *_workspace(),
        sa.Column("due_on", sa.Date(), nullable=True),
        sa.Column("done_on", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "kind in ('material-ready', 'production-done', 'inspection-done')",
            name="ck_milestone_kind",
        ),
    )
    op.create_table(
        "order_dispatch",
        *_id("dispatch_id", key=True),
        *_workspace(),
        *_id("sales_order_id", order),
        sa.Column("dispatched_on", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(length=60), nullable=True),
        sa.Column("delivered_on", sa.Date(), nullable=True),
        sa.Column("proof_reference", sa.String(length=60), nullable=True),
        *_added(),
        *_removed(),
        sa.CheckConstraint(
            "delivered_on is null or delivered_on >= dispatched_on", name="ck_dispatch_dates"
        ),
        sa.CheckConstraint(
            "proof_reference is null or delivered_on is not null", name="ck_dispatch_proof"
        ),
        sa.CheckConstraint(_REMOVED_BY_PERSON, name="ck_dispatch_removed_by_person"),
    )
    op.create_index(
        "ix_dispatch_workspace_order", "order_dispatch", ["workspace_id", "sales_order_id"]
    )
    op.create_table(
        "order_dispatch_line",
        *_id("dispatch_id", "order_dispatch.dispatch_id", key=True),
        *_id("line_id", "sales_order_line.line_id", key=True),
        *_workspace(),
        sa.Column("quantity", sa.Numeric(15, 3), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_dispatch_quantity"),
    )
    op.create_table(
        "material_list",
        *_id("list_id", key=True),
        *_workspace(),
        *_id("sales_order_id", order),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        *_added(),
    )
    op.create_index(
        "ix_material_workspace_order", "material_list", ["workspace_id", "sales_order_id"]
    )
    op.create_table(
        "material_line",
        *_id("list_id", "material_list.list_id", key=True),
        sa.Column("file_row", sa.Integer(), primary_key=True, autoincrement=False),
        *_workspace(),
        *_item(),
        sa.Column("needed", sa.Numeric(15, 3), nullable=False),
        sa.Column("available", sa.Numeric(15, 3), nullable=False),
        sa.CheckConstraint("needed > 0 and available >= 0", name="ck_material_quantities"),
    )
    op.create_table(
        "order_supply",
        *_id("sales_order_id", order, key=True),
        *_id("purchase_order_id", "purchase_order.order_id", key=True),
        *_workspace(),
    )


def downgrade() -> None:
    for table in _TABLES:
        op.drop_table(table)
