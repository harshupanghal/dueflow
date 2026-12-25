"""Which actions only an Owner may take (BR1.7). No component keeps its own copy.

``audit.gate.authorize`` refuses a request with this rule and audits the refusal.
"""

from __future__ import annotations

from app.platform.context import WorkspaceContext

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
        "manage-knowledge",
        "manage-workspace",
        "manage-sources",
    }
)


def is_allowed(ctx: WorkspaceContext, action: str) -> bool:
    return ctx.is_owner or action not in OWNER_ONLY_ACTIONS
