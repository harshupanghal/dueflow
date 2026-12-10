"""Line matches (FR8.5) and CSV documents (FR4.2)."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


_BEFORE = "mime_type in ('application/pdf', 'image/png', 'image/jpeg', 'text/plain')"
_AFTER = "mime_type in ('application/pdf', 'image/png', 'image/jpeg', 'text/plain', 'text/csv')"


def _file_types(rule: str) -> None:
    op.drop_constraint("ck_document_mime", "document", type_="check")
    op.create_check_constraint("ck_document_mime", "document", rule)


def upgrade() -> None:
    _file_types(_AFTER)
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
    _file_types(_BEFORE)
