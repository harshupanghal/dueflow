"""Case state machine decisions (BR9.1 to BR9.5, BR2.5, BR4.4): pure, no I/O.

Only the transitions of the Case states table are applied; everything else is refused whoever asks.
The database operations live in ``service.py`` and call these functions for every decision.
"""

from __future__ import annotations

from datetime import datetime, timedelta

ALL_STATES = (
    "new",
    "documents-ready",
    "values-review",
    "ready-for-checks",
    "checks-complete",
    "awaiting-approval",
    "sent",
    "accepted",
    "closed",
)

# name -> (states it may start from, state it moves to). Names come from functional-spec.md.
REQUESTABLE: dict[str, tuple[frozenset[str], str]] = {
    "start-values-review": (frozenset({"documents-ready"}), "values-review"),
    "mark-ready-for-checks": (frozenset({"values-review"}), "ready-for-checks"),
    "complete-checks": (frozenset({"ready-for-checks"}), "checks-complete"),
    "request-approval": (frozenset({"checks-complete"}), "awaiting-approval"),
    "reject-approval": (frozenset({"awaiting-approval"}), "checks-complete"),
    "void-approval": (frozenset({"awaiting-approval"}), "checks-complete"),
    "request-acceptance": (frozenset({"sent"}), "sent"),
    "accept": (frozenset({"sent"}), "accepted"),
    "close": (frozenset({"checks-complete", "sent", "accepted"}), "closed"),
    "reopen": (frozenset({"closed"}), "ready-for-checks"),
}

# A closed case is deleted this long after closing, and can be reopened only before that (FR13).
RETENTION = timedelta(days=90)

_DOCUMENT_CHANGE_TARGET = {
    "new": "documents-ready",
    "documents-ready": "documents-ready",
    "values-review": "values-review",
    "ready-for-checks": "ready-for-checks",
    "checks-complete": "ready-for-checks",
    "sent": "ready-for-checks",
}

_VALUE_CHANGE_TARGET = {
    "documents-ready": "documents-ready",
    "values-review": "values-review",
    "ready-for-checks": "ready-for-checks",
    "checks-complete": "ready-for-checks",
    "awaiting-approval": "ready-for-checks",
    "sent": "ready-for-checks",
}

_OUTCOME_STATE = {"sent": "sent", "failed": "checks-complete", "unknown": None}


class TransitionRefused(Exception):
    """The request is not allowed; ``reason`` is a short code for the API ``details.reason``."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _require_no_marker(marker: str) -> None:
    if marker != "none":
        raise TransitionRefused(f"send_marker_{marker}")


def target_state(name: str, state: str, marker: str) -> str:
    """The state a requested transition leads to, or ``TransitionRefused``."""
    if name not in REQUESTABLE:
        raise TransitionRefused("unknown_transition")
    _require_no_marker(marker)
    allowed_from, target = REQUESTABLE[name]
    if state not in allowed_from:
        raise TransitionRefused("not_allowed_from_state")
    return target


def deletion_due(closed_at: datetime | None, now: datetime) -> bool:
    return closed_at is not None and now >= closed_at + RETENTION


def check_deletion_allowed(marker: str) -> None:
    """Deletion is refused while a send is pending or its outcome unknown."""
    if marker != "none":
        raise TransitionRefused("send_pending_or_unknown")


def document_change_target(state: str, marker: str) -> str:
    """State after an accepted document change (BR2.5); refused while a send is pending or unknown."""
    _require_no_marker(marker)
    if state not in _DOCUMENT_CHANGE_TARGET:
        raise TransitionRefused("not_allowed_from_state")
    return _DOCUMENT_CHANGE_TARGET[state]


def value_change_target(state: str, marker: str) -> str:
    """State after a confirmed or corrected value (BR4.4); refused while a send is pending or unknown."""
    _require_no_marker(marker)
    if state not in _VALUE_CHANGE_TARGET:
        raise TransitionRefused("not_allowed_from_state")
    return _VALUE_CHANGE_TARGET[state]


def check_marker_can_be_set(
    state: str, marker: str, *, approval_content_version: int, content_version: int
) -> None:
    """BR9.4: only for the current approval of an awaiting-approval case with no marker."""
    if state != "awaiting-approval":
        raise TransitionRefused("not_allowed_from_state")
    _require_no_marker(marker)
    if approval_content_version != content_version:
        raise TransitionRefused("content_version_mismatch")


def outcome_effect(
    marker: str, marker_approval_id: str | None, approval_id: str, outcome: str
) -> tuple[str | None, str]:
    """BR9.5: ``(new state or None to keep it, new marker)`` for a send outcome, or refuse."""
    if marker == "none":
        raise TransitionRefused(
            "outcome_already_recorded" if approval_id == marker_approval_id else "approval_mismatch"
        )
    if approval_id != marker_approval_id:
        raise TransitionRefused("approval_mismatch")
    if marker == "unknown" and outcome == "unknown":
        raise TransitionRefused("outcome_already_recorded")
    return _OUTCOME_STATE[outcome], "unknown" if outcome == "unknown" else "none"
