"""Accept, close, reopen, request acceptance and settle an unknown send. Case decides each move."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.approval.views import release_draft
from app.case import service as case_service
from app.delivery import attempts
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.errors import transition_refused, version_conflict
from app.platform.models import Case

# action -> the permission it needs (None: any role)
PERMISSIONS: dict[str, str | None] = {
    "request-acceptance": None,
    "accept": "accept",
    "close": "close",
    "reopen": "reopen",
    "resolve-send-delivered": "resolve-send",
    "resolve-send-not-sent": "resolve-send",
}
_RESOLVED = {"resolve-send-delivered": "sent", "resolve-send-not-sent": "failed"}


def apply_action(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    action: str,
    version: int,
    *,
    now: Clock = utc_now,
) -> Case:
    if action not in _RESOLVED:
        return case_service.request_transition(session, ctx, case_id, action, version, now=now)
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    if case.version != version:
        raise version_conflict(case.version)
    approval_id = case.send_marker_approval_id
    if case.send_marker != "unknown" or approval_id is None:
        raise transition_refused("send_marker_not_unknown", case.state)
    outcome = _RESOLVED[action]
    case = case_service.record_send_outcome(session, ctx, case_id, approval_id, outcome, now=now)
    attempts.settle(session, ctx.workspace_id, approval_id, outcome)
    if outcome == "failed":
        release_draft(session, ctx, approval_id)
    return case
