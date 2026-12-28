"""Accounts outside DueFlow that an Owner connected, with their keys encrypted. Only an addition."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connection",
        sa.Column("connection_id", sa.String(36), primary_key=True),
        sa.Column(
            "workspace_id", sa.String(36), sa.ForeignKey("workspace.workspace_id"), nullable=False
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("label", sa.String(160), nullable=False),
        sa.Column("secret", sa.LargeBinary(), nullable=False),
        sa.Column("key_id", sa.String(40), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        sa.Column("added_by", sa.String(36), sa.ForeignKey("app_user.user_id"), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_problem", sa.String(300), nullable=True),
        sa.UniqueConstraint("workspace_id", "kind", name="uq_connection_workspace_kind"),
        sa.CheckConstraint(
            "kind in ('zoho', 'razorpay', 'gst-check', 'mailbox', 'tally')",
            name="ck_connection_kind",
        ),
    )


def downgrade() -> None:
    op.drop_table("connection")
