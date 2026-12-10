"""Buyer replies and their classification job (FR10.7)."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _job_kind(condition: str) -> None:
    op.drop_constraint("ck_job_kind", "job", type_="check")
    op.create_check_constraint("ck_job_kind", "job", condition)


EVENTS = (
    "case-created", "document-added", "extraction", "value-confirmed", "checks-run", "draft",
    "approval-requested", "approved", "rejected", "sent", "send-failed", "send-unknown",
    "state-change",
)  # fmt: skip


def _timeline_types(events: tuple[str, ...]) -> None:
    op.drop_constraint("ck_timeline_type", "timeline_event", type_="check")
    listed = ", ".join(repr(e) for e in events)
    op.create_check_constraint("ck_timeline_type", "timeline_event", f"event_type in ({listed})")


def upgrade() -> None:
    op.create_table(
        "reply",
        sa.Column("reply_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(length=20), nullable=True),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["case_id"], ["case.case_id"]),
        sa.CheckConstraint(
            "classification is null or classification in ('correction-request', "
            "'partial-acceptance', 'objection', 'acceptance', 'other')",
            name="ck_reply_classification",
        ),
        sa.CheckConstraint(
            "status in ('none', 'proposed', 'confirmed', 'unavailable')", name="ck_reply_status"
        ),
    )
    op.create_index("ix_reply_workspace_case", "reply", ["workspace_id", "case_id"])
    _job_kind("kind in ('extraction', 'reply-classification')")
    _timeline_types((*EVENTS, "reply", "classification"))


def downgrade() -> None:
    op.execute("delete from job where kind = 'reply-classification'")
    _job_kind("kind = 'extraction'")
    op.execute("delete from timeline_event where event_type in ('reply', 'classification')")
    _timeline_types(EVENTS)
    op.drop_index("ix_reply_workspace_case", table_name="reply")
    op.drop_table("reply")
