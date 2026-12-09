"""The single permission function (BR1.7, C3 ``authorize``). No component keeps its own copy.

A refusal writes an ``authorization-refused`` audit entry in its own short transaction so it is kept
even though the request itself ends in an error.
"""

from __future__ import annotations

from app.audit.recorder import record
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import forbidden

OWNER_ONLY_ACTIONS = frozenset(
    {
        "approve-send",
        "reject-send",
        "set-ai-processing",
        "accept",
        "close",
        "reopen",
        "delete",
        "resolve-send",
        "manage-users",
        "read-audit-log",
    }
)


def is_allowed(ctx: WorkspaceContext, action: str) -> bool:
    return ctx.is_owner or action not in OWNER_ONLY_ACTIONS


def authorize(
    db: Database,
    ctx: WorkspaceContext,
    action: str,
    *,
    case_id: str | None = None,
    now: Clock = utc_now,
) -> None:
    """Raise 403 and audit the refusal when ``ctx`` may not perform ``action``."""
    if is_allowed(ctx, action):
        return
    with db.begin() as session:
        record(session, ctx, "authorization-refused", case_id=case_id, outcome="refused", now=now)
    raise forbidden()
