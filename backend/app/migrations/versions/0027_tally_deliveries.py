"""What the program beside Tally sent last, encrypted, until a person uses it. Only an addition."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tally_delivery",
        sa.Column("delivery_id", sa.String(36), primary_key=True),
        sa.Column(
            "workspace_id", sa.String(36), sa.ForeignKey("workspace.workspace_id"), nullable=False
        ),
        sa.Column(
            "connection_id",
            sa.String(36),
            sa.ForeignKey("connection.connection_id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("data", sa.LargeBinary, nullable=False),
        sa.Column("key_id", sa.String(40), nullable=False),
        sa.Column("nonce", sa.LargeBinary, nullable=False),
        sa.Column("row_count", sa.Integer, nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "kind", name="uq_tally_delivery_workspace_kind"),
        sa.CheckConstraint("kind in ('stock', 'orders')", name="ck_tally_delivery_kind"),
    )


def downgrade() -> None:
    op.drop_table("tally_delivery")
