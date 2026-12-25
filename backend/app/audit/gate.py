"""Refuses an action the person may not take (BR1.7, C3 ``authorize``), and audits the refusal.

The entry is written in its own short transaction so it is kept even though the request itself ends
in an error.
"""

from __future__ import annotations

from app.audit.recorder import record
from app.platform.authz import is_allowed
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import forbidden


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
