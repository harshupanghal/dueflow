"""Line matches (FR8.5)."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "line_match",
        sa.Column("match_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("po_line_ref", sa.String(length=40), nullable=False),
        sa.Column("invoice_line_ref", sa.String(length=40), nullable=True),
        sa.Column("delivery_line_ref", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("decided_by", sa.String(length=36), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["case_id"], ["case.case_id"]),
        sa.ForeignKeyConstraint(["decided_by"], ["app_user.user_id"]),
        sa.UniqueConstraint("case_id", "po_line_ref", name="uq_line_match_po"),
        sa.CheckConstraint("status in ('confirmed', 'no-match')", name="ck_line_match_status"),
    )


def downgrade() -> None:
    op.drop_table("line_match")
