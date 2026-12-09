"""Case operations (C2): the only code that changes a case's state, marker or version.

Every operation runs in the caller's transaction, locks the case row, and writes the timeline event
and the audit entry with the change (BR9.6, BR10.1). Decisions come from ``transitions.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case.transitions import (
    TransitionRefused,
    check_marker_can_be_set,
    document_change_target,
    outcome_effect,
    target_state,
    value_change_target,
)
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import AppError, transition_refused, version_conflict
from app.platform.models import Buyer, BuyerContact, Case, TimelineEvent

_CONFLICT_REASONS = frozenset(
    {"outcome_already_recorded", "approval_mismatch", "content_version_mismatch"}
)


def refusal_to_error(exc: TransitionRefused, state: str | None = None) -> AppError:
    """Map a pure refusal to the contract error: a conflict for stale outcomes, else transition_refused."""
    if exc.reason in _CONFLICT_REASONS:
        return AppError(
            "conflict", "The request conflicts with the current state.", {"reason": exc.reason}
        )
    return transition_refused(exc.reason, state)


def get_case(
    session: Session, ctx: WorkspaceContext, case_id: str, *, for_update: bool = False
) -> Case:
    return scoped(session, ctx, Case, "case_id").require(
        case_id, for_update=for_update, what="The case"
    )


def add_timeline(
    session: Session,
    ctx: WorkspaceContext,
    case: Case,
    event_type: str,
    summary: str,
    *,
    now: Clock = utc_now,
) -> None:
    session.add(
        TimelineEvent(
            event_id=new_id(),
            case_id=case.case_id,
            workspace_id=ctx.workspace_id,
            event_type=event_type,
            actor_id=ctx.user_id,
            occurred_at=now(),
            summary=summary[:200],
        )
    )


def _bump_version(case: Case, now: Clock) -> None:
    case.version += 1
    case.updated_at = now()


def _move(session: Session, ctx: WorkspaceContext, case: Case, new_state: str, now: Clock) -> None:
    old = case.state
    case.state = new_state
    add_timeline(session, ctx, case, "state-change", f"State {old} to {new_state}", now=now)
    record(session, ctx, "state-changed", case_id=case.case_id, ref=("case", case.case_id), now=now)


def request_transition(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    name: str,
    expected_version: int,
    *,
    now: Clock = utc_now,
) -> Case:
    """Apply a named transition if the case is at ``expected_version`` and the table allows it."""
    case = get_case(session, ctx, case_id, for_update=True)
    if case.version != expected_version:
        raise version_conflict(case.version)
    try:
        new_state = target_state(name, case.state, case.send_marker)
    except TransitionRefused as exc:
        raise refusal_to_error(exc, case.state) from exc
    _move(session, ctx, case, new_state, now)
    _bump_version(case, now)
    return case


def register_document_change(
    session: Session, ctx: WorkspaceContext, case_id: str, *, now: Clock = utc_now
) -> Case:
    """Called by the API layer before DocumentStore stores a file (BR2.5, ADR-002)."""
    case = get_case(session, ctx, case_id, for_update=True)
    try:
        new_state = document_change_target(case.state, case.send_marker)
    except TransitionRefused as exc:
        raise refusal_to_error(exc, case.state) from exc
    case.content_version += 1
    if new_state != case.state:
        _move(session, ctx, case, new_state, now)
    _bump_version(case, now)
    return case


def bump_content_version(
    session: Session, ctx: WorkspaceContext, case_id: str, *, now: Clock = utc_now
) -> int:
    """Called by ValueReview on every confirmed or corrected value (BR4.4, BR9.3)."""
    case = get_case(session, ctx, case_id, for_update=True)
    try:
        new_state = value_change_target(case.state, case.send_marker)
    except TransitionRefused as exc:
        raise refusal_to_error(exc, case.state) from exc
    case.content_version += 1
    if new_state != case.state:
        _move(session, ctx, case, new_state, now)
    _bump_version(case, now)
    return case.content_version


def set_send_marker(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    approval_id: str,
    approval_content_version: int,
    *,
    now: Clock = utc_now,
) -> Case:
    case = get_case(session, ctx, case_id, for_update=True)
    try:
        check_marker_can_be_set(
            case.state,
            case.send_marker,
            approval_content_version=approval_content_version,
            content_version=case.content_version,
        )
    except TransitionRefused as exc:
        raise refusal_to_error(exc, case.state) from exc
    case.send_marker = "pending"
    case.send_marker_approval_id = approval_id
    case.send_marker_set_at = now()
    _bump_version(case, now)
    return case


_OUTCOME_EVENT = {"sent": "sent", "failed": "send-failed", "unknown": "send-unknown"}


def record_send_outcome(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    approval_id: str,
    outcome: str,
    *,
    now: Clock = utc_now,
) -> Case:
    case = get_case(session, ctx, case_id, for_update=True)
    try:
        new_state, new_marker = outcome_effect(
            case.send_marker, case.send_marker_approval_id, approval_id, outcome
        )
    except TransitionRefused as exc:
        raise refusal_to_error(exc, case.state) from exc
    case.send_marker = new_marker
    add_timeline(session, ctx, case, _OUTCOME_EVENT[outcome], f"Send outcome {outcome}", now=now)
    if new_state is not None:
        _move(session, ctx, case, new_state, now)
    _bump_version(case, now)
    return case


@dataclass(frozen=True)
class StaleMarker:
    case_id: str
    workspace_id: str
    approval_id: str


def list_stale_markers(
    session: Session, workspace_id: str, older_than_minutes: int, *, now: Clock = utc_now
) -> list[StaleMarker]:
    """Cases of one workspace whose marker is pending and older than the limit (BR8.4)."""
    cutoff = now() - timedelta(minutes=older_than_minutes)
    stmt = select(Case).where(
        Case.workspace_id == workspace_id,
        Case.send_marker == "pending",
        Case.send_marker_set_at < cutoff,
    )
    return [
        StaleMarker(c.case_id, c.workspace_id, c.send_marker_approval_id or "")
        for c in session.execute(stmt).scalars()
    ]


def lookup_saved_contact(
    session: Session, ctx: WorkspaceContext, contact_id: str
) -> tuple[BuyerContact, Buyer]:
    """C2 ``getContact``: a saved contact with its buyer, of this workspace only."""
    contact = scoped(session, ctx, BuyerContact, "contact_id").require(
        contact_id, what="The contact"
    )
    buyer = scoped(session, ctx, Buyer, "buyer_id").require(contact.buyer_id, what="The buyer")
    return contact, buyer


def case_snapshot(case: Case) -> dict[str, Any]:
    return {"caseId": case.case_id, "state": case.state, "version": case.version}
