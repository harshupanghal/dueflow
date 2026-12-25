"""Goods received against a purchase order. New tables only; the downgrade drops them."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "order_receipt",
        sa.Column("receipt_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("order_id", sa.String(length=36), nullable=False),
        sa.Column("received_on", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(length=60), nullable=True),
        sa.Column("added_by", sa.String(length=36), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_by", sa.String(length=36), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["order_id"], ["purchase_order.order_id"]),
        sa.ForeignKeyConstraint(["added_by"], ["app_user.user_id"]),
        sa.ForeignKeyConstraint(["removed_by"], ["app_user.user_id"]),
        sa.CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_receipt_removed_by_person"
        ),
    )
    op.create_index("ix_receipt_workspace_order", "order_receipt", ["workspace_id", "order_id"])
    op.create_table(
        "order_receipt_line",
        sa.Column("receipt_id", sa.String(length=36), primary_key=True),
        sa.Column("line_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("quantity", sa.Numeric(15, 3), nullable=False),
        sa.ForeignKeyConstraint(["receipt_id"], ["order_receipt.receipt_id"]),
        sa.ForeignKeyConstraint(["line_id"], ["procurement_line.line_id"]),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.CheckConstraint("quantity > 0", name="ck_receipt_quantity"),
    )


def downgrade() -> None:
    op.drop_table("order_receipt_line")
    op.drop_table("order_receipt")
