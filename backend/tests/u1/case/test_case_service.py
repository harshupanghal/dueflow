"""Step 9 service operations on the real database: versions, markers, timeline and audit together."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.audit.recorder import entries_for_test
from app.case import service as cs
from app.platform.context import WorkspaceContext
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import AppUser, Buyer, Case, TimelineEvent, Workspace
from tests.u1.factories import (
    NOW,
    ctx_for,
    make_buyer,
    make_case,
    make_contact,
    make_user,
    make_workspace,
)

pytestmark = pytest.mark.db


@pytest.fixture()
def world(migrated_db: Database):
    with migrated_db.begin() as s:
        ws = make_workspace(s)
        user = make_user(s, ws)
        buyer = make_buyer(s, ws)
        return ws.workspace_id, user.user_id, buyer.buyer_id


def new_case(db: Database, world, state: str = "new", **extra) -> tuple[WorkspaceContext, str]:
    ws_id, user_id, buyer_id = world
    with db.begin() as s:
        ws, user, buyer = s.get(Workspace, ws_id), s.get(AppUser, user_id), s.get(Buyer, buyer_id)
        case = make_case(s, ws, buyer, user, state=state, **extra)
        return ctx_for(ws, user), case.case_id


def clock(delta_minutes: int = 0):
    return lambda: NOW + timedelta(minutes=delta_minutes)


def test_transition_moves_state_and_writes_timeline_audit_and_version(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "documents-ready")
    with migrated_db.begin() as s:
        case = cs.request_transition(s, ctx, cid, "start-values-review", 1, now=clock())
        assert (case.state, case.version) == ("values-review", 2)
    with migrated_db.begin() as s:
        assert [
            e.event_type
            for e in s.execute(select(TimelineEvent).where(TimelineEvent.case_id == cid)).scalars()
        ] == ["state-change"]
        assert [e.action for e in entries_for_test(s, ctx.workspace_id) if e.case_id == cid] == [
            "state-changed"
        ]


def test_stale_expected_version_is_a_version_conflict(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world, "documents-ready")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.request_transition(s, ctx, cid, "start-values-review", 7)
    assert err.value.code == "version_conflict" and err.value.details == {"currentVersion": 1}


def test_refused_transition_is_a_409_with_reason_and_changes_nothing(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "new")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.request_transition(s, ctx, cid, "complete-checks", 1)
    assert (
        err.value.code == "transition_refused"
        and err.value.details["reason"] == "not_allowed_from_state"
    )
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.request_transition(s, ctx, cid, "accept", 1)
    assert err.value.details["reason"] == "lifecycle_not_available"
    with migrated_db.begin() as s:
        assert cs.get_case(s, ctx, cid).version == 1


def test_other_workspace_case_is_not_found(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world)
    with migrated_db.begin() as s:
        other = make_workspace(s, "Other")
        intruder = ctx_for(other, make_user(s, other))
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.request_transition(s, intruder, cid, "start-values-review", 1)
    assert err.value.code == "not_found"


def test_register_document_change_raises_content_version_and_moves_state(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "new")
    with migrated_db.begin() as s:
        case = cs.register_document_change(s, ctx, cid, now=clock())
        assert (case.state, case.content_version, case.version) == ("documents-ready", 1, 2)
        case = cs.register_document_change(s, ctx, cid, now=clock())
        assert (case.state, case.content_version) == ("documents-ready", 2)  # same state, no move


def test_register_document_change_from_checks_complete_returns_to_ready(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "checks-complete", content_version=3)
    with migrated_db.begin() as s:
        case = cs.register_document_change(s, ctx, cid)
        assert (case.state, case.content_version) == ("ready-for-checks", 4)


def test_register_document_change_refused_in_awaiting_approval(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "awaiting-approval")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.register_document_change(s, ctx, cid)
    assert err.value.code == "transition_refused"


def test_bump_content_version_returns_checks_complete_case_to_ready(
    migrated_db: Database, world
) -> None:
    ctx, cid = new_case(migrated_db, world, "checks-complete", content_version=2)
    with migrated_db.begin() as s:
        assert cs.bump_content_version(s, ctx, cid) == 3
        assert cs.get_case(s, ctx, cid).state == "ready-for-checks"


def test_bump_content_version_keeps_values_review_state(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world, "values-review")
    with migrated_db.begin() as s:
        assert cs.bump_content_version(s, ctx, cid) == 1
        assert cs.get_case(s, ctx, cid).state == "values-review"


def test_bump_refused_while_marker_pending(migrated_db: Database, world) -> None:
    ctx, cid = new_case(
        migrated_db, world, "awaiting-approval", send_marker="pending",
        send_marker_approval_id="a1", send_marker_set_at=NOW,
    )  # fmt: skip
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.bump_content_version(s, ctx, cid)
    assert err.value.details["reason"] == "send_marker_pending"


def test_set_marker_then_record_sent(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world, "awaiting-approval", content_version=2)
    with migrated_db.begin() as s:
        case = cs.set_send_marker(
            s, ctx, cid, "11111111-1111-1111-1111-111111111111", 2, now=clock()
        )
        assert (case.send_marker, case.send_marker_approval_id) == (
            "pending",
            "11111111-1111-1111-1111-111111111111",
        )
        case = cs.record_send_outcome(s, ctx, cid, "11111111-1111-1111-1111-111111111111", "sent")
        assert (case.state, case.send_marker) == ("sent", "none")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:  # a duplicate outcome
        cs.record_send_outcome(s, ctx, cid, "11111111-1111-1111-1111-111111111111", "sent")
    assert (
        err.value.code == "conflict" and err.value.details["reason"] == "outcome_already_recorded"
    )


def test_set_marker_refuses_a_stale_approval_version(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world, "awaiting-approval", content_version=5)
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.set_send_marker(s, ctx, cid, "a", 4)
    assert err.value.details["reason"] == "content_version_mismatch"


def test_record_failed_and_unknown_outcomes(migrated_db: Database, world) -> None:
    ctx, cid = new_case(migrated_db, world, "awaiting-approval", content_version=1)
    approval = "22222222-2222-2222-2222-222222222222"
    with migrated_db.begin() as s:
        cs.set_send_marker(s, ctx, cid, approval, 1)
        case = cs.record_send_outcome(s, ctx, cid, approval, "unknown")
        assert (case.state, case.send_marker) == ("awaiting-approval", "unknown")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        cs.record_send_outcome(s, ctx, cid, "33333333-3333-3333-3333-333333333333", "sent")
    assert err.value.details["reason"] == "approval_mismatch"
    ctx2, cid2 = new_case(migrated_db, world, "awaiting-approval", content_version=1)
    with migrated_db.begin() as s:
        cs.set_send_marker(s, ctx2, cid2, approval, 1)
        case = cs.record_send_outcome(s, ctx2, cid2, approval, "failed")
        assert (case.state, case.send_marker) == ("checks-complete", "none")


def test_list_stale_markers_filters_by_age_state_and_workspace(
    migrated_db: Database, world
) -> None:
    ws_id = world[0]
    approval = "44444444-4444-4444-4444-444444444444"
    old_ctx, old_id = new_case(migrated_db, world, "awaiting-approval", content_version=1)
    new_ctx, new_id_ = new_case(migrated_db, world, "awaiting-approval", content_version=1)
    unk_ctx, unk_id = new_case(migrated_db, world, "awaiting-approval", content_version=1)
    with migrated_db.begin() as s:
        cs.set_send_marker(s, old_ctx, old_id, approval, 1, now=clock(-30))
        cs.set_send_marker(s, new_ctx, new_id_, approval, 1, now=clock(-2))
        cs.set_send_marker(s, unk_ctx, unk_id, approval, 1, now=clock(-60))
        cs.record_send_outcome(s, unk_ctx, unk_id, approval, "unknown")
    with migrated_db.begin() as s:
        stale = cs.list_stale_markers(s, ws_id, 10, now=clock())
        assert [c.case_id for c in stale] == [old_id]
        assert stale[0].approval_id == approval
        assert cs.list_stale_markers(s, "another-workspace", 10, now=clock()) == []


def test_lookup_saved_contact_is_workspace_scoped(migrated_db: Database, world) -> None:
    ws_id, user_id, buyer_id = world
    with migrated_db.begin() as s:
        ws, user, buyer = s.get(Workspace, ws_id), s.get(AppUser, user_id), s.get(Buyer, buyer_id)
        contact = make_contact(s, ws, buyer, user)
        ctx = ctx_for(ws, user)
        found, found_buyer = cs.lookup_saved_contact(s, ctx, contact.contact_id)
        assert found.contact_id == contact.contact_id and found_buyer.buyer_id == buyer_id
        other = make_workspace(s, "Other")
        with pytest.raises(AppError):
            cs.lookup_saved_contact(s, ctx_for(other, make_user(s, other)), contact.contact_id)
        assert s.get(Case, "x") is None
