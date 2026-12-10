"""Case deletion: deletion records, and audit entries that outlive their case (FR13, FR12.2)."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _audit_case_keys() -> list[str]:
    found = sa.inspect(op.get_bind()).get_foreign_keys("audit_entry")
    return [str(k["name"]) for k in found if k["constrained_columns"] == ["case_id"]]


def upgrade() -> None:
    for name in _audit_case_keys():
        op.drop_constraint(name, "audit_entry", type_="foreignkey")
    op.create_table(
        "deletion_record",
        sa.Column("deletion_record_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("deleted_by", sa.String(length=36), nullable=False),
        sa.Column("reason", sa.String(length=10), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.UniqueConstraint("case_id", name="uq_deletion_record_case"),
        sa.CheckConstraint("reason in ('manual', 'automatic')", name="ck_deletion_reason"),
    )


def downgrade() -> None:
    op.drop_table("deletion_record")
    op.execute(
        'update audit_entry set case_id = null where case_id not in (select case_id from "case")'
    )
    op.create_foreign_key(
        "audit_entry_case_id_fkey", "audit_entry", "case", ["case_id"], ["case_id"]
    )
