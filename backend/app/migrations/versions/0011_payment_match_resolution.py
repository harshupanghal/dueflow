"""A person can assign, reassign or clear the case on a payment transaction.

``resolved_by``/``resolved_at`` are set only by a human resolution (``app.payments.service.
resolve_match``); an automatic match from ingestion leaves both null. No status enum change: the
existing ``ck_match_case_iff_resolved`` constraint already covers every outcome this produces.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("payment_match", sa.Column("resolved_by", sa.String(length=36), nullable=True))
    op.add_column(
        "payment_match", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_payment_match_resolved_by", "payment_match", "app_user", ["resolved_by"], ["user_id"]
    )


def downgrade() -> None:
    op.drop_constraint("fk_payment_match_resolved_by", "payment_match", type_="foreignkey")
    op.drop_column("payment_match", "resolved_at")
    op.drop_column("payment_match", "resolved_by")
