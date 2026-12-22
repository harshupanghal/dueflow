"""What the interface may offer for a case; the backend still checks every request."""

from __future__ import annotations

from app.platform.models import Case

# What each state allows; the owner-only rows are filtered by role in ``allowed_actions``.
_BY_STATE: dict[str, tuple[str, ...]] = {
    "new": ("upload-documents", "add-buyer-email"),
    "documents-ready": (
        "upload-documents", "add-buyer-email", "run-extraction", "start-values-review", "edit-values",
    ),
    "values-review": ("upload-documents", "add-buyer-email", "run-extraction", "edit-values", "mark-ready-for-checks"),
    "ready-for-checks": ("upload-documents", "add-buyer-email", "edit-values", "run-checks", "resolve-exception"),
    "checks-complete": (
        "upload-documents", "add-buyer-email", "edit-values", "run-checks", "create-draft", "request-approval",
        "close", "resolve-exception",
    ),
    "awaiting-approval": ("view-approval",),
    "sent": (
        "edit-values", "upload-documents", "add-buyer-email", "request-acceptance", "accept", "close",
        "resolve-exception",
    ),
    "accepted": ("close", "resolve-exception"),
    "closed": ("reopen",),
}  # fmt: skip
OWNER_ONLY = frozenset(
    {"approve", "reject-approval", "accept", "close", "reopen", "resolve-send", "delete"}
)


def allowed_actions(case: Case, role: str) -> list[str]:
    actions = list(_BY_STATE.get(case.state, ()))
    if case.state == "awaiting-approval" and case.send_marker == "none":
        actions += ["approve", "reject-approval"]
    if case.send_marker == "unknown":
        actions.append("resolve-send")
    if case.send_marker == "none" and case.deletion_status == "none":
        actions.append("delete")
    if case.deletion_status == "deleting":
        actions = []
    return [a for a in actions if role == "owner" or a not in OWNER_ONLY]
