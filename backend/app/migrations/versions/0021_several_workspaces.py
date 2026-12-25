"""One address may belong to several workspaces, once in each.

Nothing stored is rewritten: the rule "an address appears once" becomes "once per workspace". Going
back is refused by the database while an address is in two workspaces.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("app_user", sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_user_workspace_email", "app_user", ["workspace_id", "email"])
    op.create_index("ix_user_email", "app_user", ["email"])
    op.drop_constraint("app_user_email_key", "app_user", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint("app_user_email_key", "app_user", ["email"])
    op.drop_index("ix_user_email", table_name="app_user")
    op.drop_constraint("uq_user_workspace_email", "app_user", type_="unique")
    op.drop_column("app_user", "last_used_at")
