"""The company's own documents and the passages they are searched by.

New tables only: nothing existing changes, so the downgrade drops them.
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def _id(name: str, target: str | None = None, *, key: bool = False, null: bool = False) -> list[Any]:
    column = sa.Column(name, sa.String(length=36), primary_key=key, nullable=null)
    return [column] if target is None else [column, sa.ForeignKeyConstraint([name], [target])]


def _moment(name: str, *, null: bool = False) -> sa.Column[Any]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=null)


def upgrade() -> None:
    op.create_table(
        "company_document",
        *_id("document_id", key=True),
        *_id("workspace_id", "workspace.workspace_id"),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("audience", sa.String(length=20), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("mime_type", sa.String(length=40), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=False),
        sa.Column("unread_pages", postgresql.JSONB(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_key", sa.String(length=200), nullable=False, unique=True),
        sa.Column("key_id", sa.String(length=40), nullable=False),
        sa.Column("nonce", sa.LargeBinary(), nullable=False),
        *_id("added_by", "app_user.user_id"),
        _moment("added_at"),
        *_id("approved_by", "app_user.user_id", null=True),
        _moment("approved_at", null=True),
        _moment("replaced_at", null=True),
        *_id("removed_by", "app_user.user_id", null=True),
        _moment("removed_at", null=True),
        sa.CheckConstraint(
            "kind in ('policy', 'procedure', 'other')", name="ck_company_document_kind"
        ),
        sa.CheckConstraint("audience in ('everyone', 'owners')", name="ck_company_document_audience"),
        sa.CheckConstraint(
            "(approved_at is null) = (approved_by is null)",
            name="ck_company_document_approved_by_person",
        ),
        sa.CheckConstraint(
            "replaced_at is null or approved_at is not null", name="ck_company_document_replaced"
        ),
        sa.CheckConstraint(
            "(removed_at is null) = (removed_by is null)",
            name="ck_company_document_removed_by_person",
        ),
    )
    op.create_index(
        "uq_company_document_in_force",
        "company_document",
        ["workspace_id", sa.text("lower(title)")],
        unique=True,
        postgresql_where=sa.text(
            "approved_at is not null and replaced_at is null and removed_at is null"
        ),
    )
    op.create_index(
        "uq_company_document_live_file",
        "company_document",
        ["workspace_id", "content_hash"],
        unique=True,
        postgresql_where=sa.text("replaced_at is null and removed_at is null"),
    )
    op.create_table(
        "document_passage",
        *_id("passage_id", key=True),
        *_id("workspace_id", "workspace.workspace_id"),
        *_id("document_id", "company_document.document_id"),
        sa.Column("page", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("terms", postgresql.ARRAY(sa.Text()), nullable=False),
    )
    op.create_index(
        "uq_passage_place", "document_passage", ["document_id", "page", "position"], unique=True
    )
    op.create_index("ix_passage_terms", "document_passage", ["terms"], postgresql_using="gin")
    op.create_index("ix_passage_workspace", "document_passage", ["workspace_id"])


def downgrade() -> None:
    for table in ("document_passage", "company_document"):
        op.drop_table(table)
