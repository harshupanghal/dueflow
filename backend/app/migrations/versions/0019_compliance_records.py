"""Records the workspace must hold, their copies, and the documents a case should hold.

New tables only: nothing existing changes, so the downgrade drops them.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

_LIVE = sa.text("removed_at is null")


def _id(name: str, target: str | None = None, *, key: bool = False, null: bool = False) -> list[Any]:
    column = sa.Column(name, sa.String(length=36), primary_key=key, nullable=null)
    return [column] if target is None else [column, sa.ForeignKeyConstraint([name], [target])]


def _people(constraint: str) -> list[Any]:
    return [
        *_id("added_by", "app_user.user_id"),
        sa.Column("added_at", sa.DateTime(timezone=True), nullable=False),
        *_id("removed_by", "app_user.user_id", null=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(removed_at is null) = (removed_by is null)", name=constraint),
    ]


def upgrade() -> None:
    op.create_table(
        "required_record",
        *_id("required_id", key=True),
        *_id("workspace_id", "workspace.workspace_id"),
        *_id("vendor_id", "vendor.vendor_id", null=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("remind_days", sa.Integer(), nullable=False),
        *_people("ck_required_removed_by_person"),
        sa.CheckConstraint("remind_days between 1 and 365", name="ck_required_remind_days"),
    )
    op.create_index(
        "uq_required_live_name",
        "required_record",
        ["workspace_id", sa.text("coalesce(vendor_id, '')"), sa.text("lower(name)")],
        unique=True,
        postgresql_where=_LIVE,
    )
    op.create_table(
        "record_copy",
        *_id("copy_id", key=True),
        *_id("workspace_id", "workspace.workspace_id"),
        *_id("required_id", "required_record.required_id"),
        sa.Column("number", sa.String(length=60), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("no_expiry", sa.Boolean(), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=40), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=200), nullable=False, unique=True),
        sa.Column("key_id", sa.String(length=40), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        *_people("ck_copy_removed_by_person"),
        sa.CheckConstraint(
            "expires_on is null or (not no_expiry and (valid_from is null or expires_on >= valid_from))",
            name="ck_copy_dates",
        ),
    )
    op.create_index(
        "uq_copy_live_file",
        "record_copy",
        ["required_id", "content_hash"],
        unique=True,
        postgresql_where=_LIVE,
    )
    op.create_index("ix_copy_workspace_required", "record_copy", ["workspace_id", "required_id"])
    op.create_table(
        "case_document_choice",
        *_id("workspace_id", "workspace.workspace_id", key=True),
        sa.Column("document_types", postgresql.JSONB(), nullable=False),
        *_id("set_by", "app_user.user_id"),
        sa.Column("set_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for table in ("case_document_choice", "record_copy", "required_record"):
        op.drop_table(table)
