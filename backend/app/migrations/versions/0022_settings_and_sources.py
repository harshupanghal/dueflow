"""A name for a person, a workspace that is being deleted, and linked sheets. Only additions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("app_user", sa.Column("display_name", sa.String(80), nullable=True))
    op.add_column("workspace", sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "data_source",
        sa.Column("source_id", sa.String(36), primary_key=True),
        sa.Column(
            "workspace_id", sa.String(36), sa.ForeignKey("workspace.workspace_id"), nullable=False
        ),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("added_by", sa.String(36), sa.ForeignKey("app_user.user_id"), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_read_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_outcome", sa.String(10), nullable=False),
        sa.Column("last_detail", sa.String(300), nullable=True),
        sa.Column("last_hash", sa.String(64), nullable=False),
        sa.Column("last_list_id", sa.String(36), nullable=False),
        sa.CheckConstraint("kind in ('stock', 'work')", name="ck_source_kind"),
        sa.CheckConstraint(
            "last_outcome in ('imported', 'unchanged', 'failed')", name="ck_source_outcome"
        ),
    )
    op.create_index("ix_data_source_workspace", "data_source", ["workspace_id"])


def downgrade() -> None:
    op.drop_table("data_source")
    op.drop_column("workspace", "closed_at")
    op.drop_column("app_user", "display_name")
