"""Credit notes, TDS and buyer deductions recorded by a person on a case.

``case_adjustment`` holds one typed amount that reduces what a case is owed. A removed row is kept
with who removed it and when. The case timeline gains one event type, ``adjustment``.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

EVENTS = (
    "case-created", "document-added", "extraction", "value-confirmed", "checks-run", "draft",
    "approval-requested", "approved", "rejected", "sent", "send-failed", "send-unknown",
    "state-change", "reply", "classification", "exception",
)  # fmt: skip


def _timeline_types(events: tuple[str, ...]) -> None:
    listed = ", ".join(repr(e) for e in events)
    op.drop_constraint("ck_timeline_type", "timeline_event", type_="check")
    op.create_check_constraint("ck_timeline_type", "timeline_event", f"event_type in ({listed})")


def upgrade() -> None:
    op.create_table(
        "case_adjustment",
        sa.Column("adjustment_id", sa.String(length=36), primary_key=True),
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("adjusted_on", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(length=100), nullable=True),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("recorded_by", sa.String(length=36), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_by", sa.String(length=36), nullable=True),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspace.workspace_id"]),
        sa.ForeignKeyConstraint(["case_id"], ["case.case_id"]),
        sa.ForeignKeyConstraint(["recorded_by"], ["app_user.user_id"]),
        sa.ForeignKeyConstraint(["removed_by"], ["app_user.user_id"]),
        sa.CheckConstraint(
            "kind in ('credit-note', 'tds', 'buyer-deduction')", name="ck_adjustment_kind"
        ),
        sa.CheckConstraint("amount > 0", name="ck_adjustment_amount"),
        sa.CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_adjustment_removed_by_person"
        ),
    )
    op.create_index("ix_adjustment_workspace_case", "case_adjustment", ["workspace_id", "case_id"])
    _timeline_types((*EVENTS, "adjustment"))


def downgrade() -> None:
    op.execute(sa.text("delete from timeline_event where event_type = 'adjustment'"))
    _timeline_types(EVENTS)
    op.drop_index("ix_adjustment_workspace_case", "case_adjustment")
    op.drop_table("case_adjustment")
