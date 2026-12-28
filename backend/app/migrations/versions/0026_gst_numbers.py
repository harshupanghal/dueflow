"""GST numbers of buyers and vendors. Only additions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

TABLES = ("buyer", "vendor")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("gst_number", sa.String(15), nullable=True))
        op.add_column(table, sa.Column("gst_status", sa.String(20), nullable=True))
        op.add_column(table, sa.Column("gst_legal_name", sa.String(200), nullable=True))
        op.add_column(
            table, sa.Column("gst_checked_at", sa.DateTime(timezone=True), nullable=True)
        )
        op.create_check_constraint(
            f"ck_{table}_gst_status", table, "gst_status in ('active','not-active','not-found')"
        )


def downgrade() -> None:
    for table in TABLES:
        op.drop_constraint(f"ck_{table}_gst_status", table)
        for column in ("gst_checked_at", "gst_legal_name", "gst_status", "gst_number"):
            op.drop_column(table, column)
