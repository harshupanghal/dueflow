"""Invitations, and users who were removed but stay on record (FR1.5)."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _user_status(statuses: str, active_rule: str) -> None:
    op.drop_constraint("ck_user_status", "app_user", type_="check")
    op.drop_constraint("ck_user_active_iff_verified", "app_user", type_="check")
    op.create_check_constraint("ck_user_status", "app_user", f"status in ({statuses})")
    op.create_check_constraint("ck_user_active_iff_verified", "app_user", active_rule)


def upgrade() -> None:
    _user_status(
        "'unverified', 'active', 'removed'",
        "status = 'removed' or (status = 'active') = (email_verified_at is not null)",
    )
    op.create_table(
        "invite",
        sa.Column("invite_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("invited_by", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["invited_by"], ["app_user.user_id"]),
        sa.CheckConstraint("role in ('accounts-executive', 'owner')", name="ck_invite_role"),
        sa.CheckConstraint("status in ('pending', 'accepted')", name="ck_invite_status"),
    )
    op.create_index(
        "uq_invite_pending_email",
        "invite",
        ["workspace_id", "email"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_table("invite")
    _user_status("'unverified', 'active'", "(status = 'active') = (email_verified_at is not null)")
