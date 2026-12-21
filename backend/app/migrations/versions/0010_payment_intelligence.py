"""Payment Intelligence: bank-statement ingestion and deterministic reconciliation.

New, workspace-scoped tables (not case-scoped): a bank statement reconciles against many cases
at once and is not itself a case action, so it does not extend ``Document``/``CaseException``,
which are both tied to exactly one case (audit `docs/audits/2026-12-19-vision-alignment-audit.md`,
decision recorded in the implementation plan). ``payment_statement`` is the uploaded file's
metadata (dedup by workspace + content hash); ``bank_transaction`` is one parsed row; the unique,
nullable-``case_id`` ``payment_match`` is the deterministic, one-outcome-per-transaction result of
``app.payments.reconcile`` (matched / amount-mismatch / unmatched / ambiguous).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "payment_statement",
        sa.Column("statement_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("uploaded_by", sa.String(length=36), nullable=False),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["uploaded_by"], ["app_user.user_id"]),
        sa.UniqueConstraint("workspace_id", "content_hash", name="uq_statement_workspace_hash"),
        sa.CheckConstraint("row_count >= 1", name="ck_statement_row_count"),
    )
    op.create_index(
        "ix_statement_workspace_uploaded", "payment_statement", ["workspace_id", "uploaded_at"]
    )

    op.create_table(
        "bank_transaction",
        sa.Column("transaction_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("statement_id", sa.String(length=36), nullable=False),
        sa.Column("line_ref", sa.String(length=10), nullable=False),
        sa.Column("txn_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("direction", sa.String(length=6), nullable=False),
        sa.Column("reference", sa.String(length=200), nullable=True),
        sa.Column("raw_row", sa.String(length=500), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["statement_id"], ["payment_statement.statement_id"]),
        sa.UniqueConstraint("statement_id", "line_ref", name="uq_transaction_statement_line"),
        sa.CheckConstraint("direction in ('credit', 'debit')", name="ck_transaction_direction"),
        sa.CheckConstraint("amount > 0", name="ck_transaction_amount"),
    )
    op.create_index(
        "ix_transaction_workspace_statement",
        "bank_transaction",
        ["workspace_id", "statement_id"],
    )

    op.create_table(
        "payment_match",
        sa.Column("match_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("transaction_id", sa.String(length=36), nullable=False, unique=True),
        sa.Column("case_id", sa.String(length=36), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("compared_values", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["transaction_id"], ["bank_transaction.transaction_id"]),
        sa.ForeignKeyConstraint(["case_id"], ["case.case_id"]),
        sa.CheckConstraint(
            "status in ('matched', 'amount-mismatch', 'unmatched', 'ambiguous')",
            name="ck_match_status",
        ),
        sa.CheckConstraint(
            "(status in ('matched', 'amount-mismatch')) = (case_id is not null)",
            name="ck_match_case_iff_resolved",
        ),
    )
    op.create_index("ix_match_workspace_case", "payment_match", ["workspace_id", "case_id"])


def downgrade() -> None:
    op.drop_index("ix_match_workspace_case", "payment_match")
    op.drop_table("payment_match")
    op.drop_index("ix_transaction_workspace_statement", "bank_transaction")
    op.drop_table("bank_transaction")
    op.drop_index("ix_statement_workspace_uploaded", "payment_statement")
    op.drop_table("payment_statement")
