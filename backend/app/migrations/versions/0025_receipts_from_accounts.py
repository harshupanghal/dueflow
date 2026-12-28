"""Which record of a connected account a receipt came from. Only an addition."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("bank_transaction", sa.Column("external_id", sa.String(80), nullable=True))
    op.create_unique_constraint(
        "uq_transaction_external_id", "bank_transaction", ["workspace_id", "external_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_transaction_external_id", "bank_transaction")
    op.drop_column("bank_transaction", "external_id")
