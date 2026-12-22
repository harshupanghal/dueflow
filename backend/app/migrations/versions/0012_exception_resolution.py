"""A person can resolve an exception, with an outcome and a note, and reopen it.

``status`` gains ``resolved``; ``resolution_outcome`` gains the three outcomes a person records
(``buyer-accepted``, ``invoice-corrected``, ``not-an-issue``). ``resolved_by``/``resolved_at`` are
set exactly while an exception is resolved, so a resolution always names who made it. The case
timeline gains one event type, ``exception``, for resolving and reopening.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

EVENTS = (
    "case-created", "document-added", "extraction", "value-confirmed", "checks-run", "draft",
    "approval-requested", "approved", "rejected", "sent", "send-failed", "send-unknown",
    "state-change", "reply", "classification",
)  # fmt: skip


def _replace(name: str, table: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _timeline_types(events: tuple[str, ...]) -> None:
    listed = ", ".join(repr(e) for e in events)
    _replace("ck_timeline_type", "timeline_event", f"event_type in ({listed})")


def upgrade() -> None:
    op.add_column("case_exception", sa.Column("resolved_by", sa.String(length=36), nullable=True))
    op.add_column(
        "case_exception", sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "case_exception", sa.Column("resolution_note", sa.String(length=500), nullable=True)
    )
    op.create_foreign_key(
        "fk_case_exception_resolved_by", "case_exception", "app_user", ["resolved_by"], ["user_id"]
    )
    _replace("ck_exception_status", "case_exception", "status in ('open', 'addressed', 'resolved')")
    _replace(
        "ck_exception_resolution",
        "case_exception",
        "resolution_outcome is null or resolution_outcome in "
        "('follow-up-sent', 'buyer-accepted', 'invoice-corrected', 'not-an-issue')",
    )
    op.create_check_constraint(
        "ck_exception_resolved_by_person",
        "case_exception",
        "(status = 'resolved') = (resolved_at is not null and resolved_by is not null)",
    )
    _timeline_types((*EVENTS, "exception"))


def downgrade() -> None:
    op.execute(sa.text("delete from timeline_event where event_type = 'exception'"))
    _timeline_types(EVENTS)
    op.drop_constraint("ck_exception_resolved_by_person", "case_exception", type_="check")
    op.execute(
        sa.text(
            "update case_exception set status = 'open', resolution_outcome = null "
            "where status = 'resolved'"
        )
    )
    _replace(
        "ck_exception_resolution",
        "case_exception",
        "resolution_outcome is null or resolution_outcome in ('follow-up-sent')",
    )
    _replace("ck_exception_status", "case_exception", "status in ('open', 'addressed')")
    op.drop_constraint("fk_case_exception_resolved_by", "case_exception", type_="foreignkey")
    op.drop_column("case_exception", "resolution_note")
    op.drop_column("case_exception", "resolved_at")
    op.drop_column("case_exception", "resolved_by")
