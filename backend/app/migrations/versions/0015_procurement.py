"""Supplier quotations, purchase orders checked against them, and their lines.

New tables only: nothing existing changes, so the downgrade drops them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

_LIVE = sa.text("removed_at is null")


def _id(name: str, *, null: bool = False) -> sa.Column[str]:
    return sa.Column(name, sa.String(length=36), nullable=null)


def _fk(column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [target])


def _file_and_people() -> list[sa.Column[object]]:
    moment = sa.DateTime(timezone=True)
    return [
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("added_by", sa.String(length=36), nullable=False),
        sa.Column("added_at", moment, nullable=False),
        sa.Column("removed_by", sa.String(length=36), nullable=True),
        sa.Column("removed_at", moment, nullable=True),
    ]


def upgrade() -> None:
    workspace = "workspace.workspace_id"
    user = "app_user.user_id"
    op.create_table(
        "vendor",
        sa.Column("vendor_id", sa.String(length=36), primary_key=True),
        _id("workspace_id"),
        sa.Column("name", sa.String(length=160), nullable=False),
        _fk("workspace_id", workspace),
    )
    op.create_index(
        "uq_vendor_workspace_lower_name", "vendor", ["workspace_id", sa.text("lower(name)")],
        unique=True,
    )  # fmt: skip
    op.create_table(
        "purchase",
        sa.Column("purchase_id", sa.String(length=36), primary_key=True),
        _id("workspace_id"),
        sa.Column("title", sa.String(length=160), nullable=False),
        _id("created_by"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        _fk("workspace_id", workspace),
        _fk("created_by", user),
    )
    op.create_index("ix_purchase_workspace_created", "purchase", ["workspace_id", "created_at"])
    op.create_table(
        "quotation",
        sa.Column("quotation_id", sa.String(length=36), primary_key=True),
        _id("workspace_id"),
        _id("purchase_id"),
        _id("vendor_id"),
        sa.Column("reference", sa.String(length=60), nullable=False),
        sa.Column("quoted_on", sa.Date(), nullable=False),
        sa.Column("valid_until", sa.Date(), nullable=True),
        sa.Column("delivery_days", sa.Integer(), nullable=True),
        sa.Column("freight", sa.Numeric(12, 2), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        *_file_and_people(),
        _fk("workspace_id", workspace),
        _fk("purchase_id", "purchase.purchase_id"),
        _fk("vendor_id", "vendor.vendor_id"),
        _fk("added_by", user),
        _fk("removed_by", user),
        sa.CheckConstraint(
            "valid_until is null or valid_until >= quoted_on", name="ck_quote_dates"
        ),
        sa.CheckConstraint("delivery_days is null or delivery_days >= 0", name="ck_quote_delivery"),
        sa.CheckConstraint("freight is null or freight >= 0", name="ck_quote_freight"),
        sa.CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_quote_removed_by_person"
        ),
    )
    op.create_index(
        "uq_quote_live_vendor", "quotation", ["purchase_id", "vendor_id"],
        unique=True, postgresql_where=_LIVE,
    )  # fmt: skip
    op.create_index("ix_quote_workspace_purchase", "quotation", ["workspace_id", "purchase_id"])
    op.create_table(
        "purchase_order",
        sa.Column("order_id", sa.String(length=36), primary_key=True),
        _id("workspace_id"),
        _id("quotation_id"),
        sa.Column("reference", sa.String(length=60), nullable=False),
        sa.Column("ordered_on", sa.Date(), nullable=False),
        *_file_and_people(),
        _fk("workspace_id", workspace),
        _fk("quotation_id", "quotation.quotation_id"),
        _fk("added_by", user),
        _fk("removed_by", user),
        sa.CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_order_removed_by_person"
        ),
    )
    op.create_index(
        "uq_order_live_reference", "purchase_order", ["workspace_id", sa.text("lower(reference)")],
        unique=True, postgresql_where=_LIVE,
    )  # fmt: skip
    op.create_index(
        "ix_order_workspace_quotation", "purchase_order", ["workspace_id", "quotation_id"]
    )
    op.create_table(
        "procurement_line",
        sa.Column("line_id", sa.String(length=36), primary_key=True),
        _id("workspace_id"),
        _id("quotation_id", null=True),
        _id("order_id", null=True),
        sa.Column("file_row", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("description", sa.String(length=200), nullable=True),
        sa.Column("unit", sa.String(length=20), nullable=True),
        sa.Column("quantity", sa.Numeric(15, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("tax_rate", sa.Numeric(5, 2), nullable=True),
        sa.Column("raw_row", sa.String(length=500), nullable=False),
        _fk("workspace_id", workspace),
        _fk("quotation_id", "quotation.quotation_id"),
        _fk("order_id", "purchase_order.order_id"),
        sa.CheckConstraint(
            "(quotation_id is null) <> (order_id is null)", name="ck_line_one_owner"
        ),
        sa.CheckConstraint("quantity > 0 and unit_price > 0", name="ck_line_positive"),
        sa.CheckConstraint("tax_rate is null or tax_rate between 0 and 100", name="ck_line_tax"),
    )
    op.create_index(
        "ix_line_workspace_quotation", "procurement_line", ["workspace_id", "quotation_id"]
    )
    op.create_index("ix_line_workspace_order", "procurement_line", ["workspace_id", "order_id"])


def downgrade() -> None:
    for table in ("procurement_line", "purchase_order", "quotation", "purchase", "vendor"):
        op.drop_table(table)
