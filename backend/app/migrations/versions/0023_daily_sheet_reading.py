"""A linked sheet may be read once a day, off until an Owner turns it on. Only additions."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "data_source",
        sa.Column("daily", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("data_source", sa.Column("daily_tried_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("data_source", "daily_tried_on")
    op.drop_column("data_source", "daily")
