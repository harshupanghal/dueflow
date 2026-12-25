"""One bank receipt can be split by a person across several cases.

``payment_allocation`` holds one part per case; the receipt's ``payment_match`` then has the new
status ``split`` and no ``case_id`` (``ck_match_case_iff_resolved`` already requires that).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

STATUSES = "'matched', 'amount-mismatch', 'unmatched', 'ambiguous'"


def _match_statuses(listed: str) -> None:
    op.drop_constraint("ck_match_status", "payment_match", type_="check")
    op.create_check_constraint("ck_match_status", "payment_match", f"status in ({listed})")


def upgrade() -> None:
    op.create_table(
        "payment_allocation",
        sa.Column("allocation_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("transaction_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["transaction_id"], ["bank_transaction.transaction_id"]),
        sa.ForeignKeyConstraint(["case_id"], ["case.case_id"]),
        sa.UniqueConstraint("transaction_id", "case_id", name="uq_allocation_transaction_case"),
        sa.CheckConstraint("amount > 0", name="ck_allocation_amount"),
    )
    op.create_index(
        "ix_allocation_workspace_case", "payment_allocation", ["workspace_id", "case_id"]
    )
    _match_statuses(f"{STATUSES}, 'split'")


def downgrade() -> None:
    op.execute(sa.text("update payment_match set status = 'unmatched' where status = 'split'"))
    _match_statuses(STATUSES)
    op.drop_index("ix_allocation_workspace_case", "payment_allocation")
    op.drop_table("payment_allocation")
