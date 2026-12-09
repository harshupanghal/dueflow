"""Step 10 (written first): the approve claim T1 (BR7.4 to BR7.7, NFR10.1), on the real database."""

from __future__ import annotations

import threading
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import select

from app.approval import approve as approve_module
from app.approval.approve import ApproveInput, claim_approval, contact_needs_address_check
from app.audit.recorder import entries_for_test
from app.case import service as cs
from app.platform.context import new_id
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import ApprovalRequest, BuyerContact, ConfirmedValue, Draft
from tests.u1.approval.world import ApprovalWorld, mark_contact_known, seed_approval
from tests.u1.factories import NOW, ctx_for, make_user, make_workspace

pytestmark = pytest.mark.db


@pytest.fixture()
def world(migrated_db: Database) -> ApprovalWorld:
    return seed_approval(migrated_db)


def claim(w: ApprovalWorld, inp: ApproveInput, ctx=None):
    with w.db.begin() as s:
        return claim_approval(s, ctx or w.owner, inp, now=lambda: NOW)


def blocked_reasons(w: ApprovalWorld, inp: ApproveInput) -> list[str]:
    with pytest.raises(AppError) as err:
        claim(w, inp)
    assert err.value.code == "approval_blocked"
    return err.value.details["reasons"]


def test_valid_claim_approves_sets_marker_and_audits(world: ApprovalWorld) -> None:
    inp = world.good_input()
    result = claim(world, inp)
    assert result.replay is False
    with world.db.begin() as s:
        approval = s.get(ApprovalRequest, world.approval_id)
        assert approval.status == "approved" and approval.decided_by == world.owner.user_id
        assert approval.idempotency_key == "key-1" and approval.content_hash == inp.content_hash
        assert approval.selected_contact_id == world.contact_id and approval.address_checked is True
        assert s.get(Draft, world.draft_id).status == "approved"
        case = cs.get_case(s, world.owner, world.case_id)
        assert (case.send_marker, case.send_marker_approval_id, case.state) == (
            "pending",
            world.approval_id,
            "awaiting-approval",
        )
        assert "approval-approved" in [e.action for e in entries_for_test(s, world.workspace_id)]


def test_only_an_owner_may_claim(world: ApprovalWorld) -> None:
    with pytest.raises(AppError) as err:
        claim(world, world.good_input(), ctx=world.executive)
    assert err.value.code == "forbidden"


def test_idempotency_key_is_required(world: ApprovalWorld) -> None:
    with pytest.raises(AppError) as err:
        claim(world, world.good_input(key=""))
    assert err.value.code == "validation_failed"


def test_approval_of_another_workspace_is_not_found(world: ApprovalWorld) -> None:
    with world.db.begin() as s:
        other = make_workspace(s, "Other")
        intruder = ctx_for(other, make_user(s, other))
    with pytest.raises(AppError) as err:
        claim(world, world.good_input(), ctx=intruder)
    assert err.value.code == "not_found"


def test_same_key_and_body_returns_the_first_result_without_a_second_claim(
    world: ApprovalWorld,
) -> None:
    inp = world.good_input()
    claim(world, inp)
    with world.db.begin() as s:
        version_after_first = cs.get_case(s, world.owner, world.case_id).version
    again = claim(world, inp)
    assert again.replay is True
    with world.db.begin() as s:
        assert cs.get_case(s, world.owner, world.case_id).version == version_after_first


def test_different_key_on_an_approved_approval_is_already_used(world: ApprovalWorld) -> None:
    claim(world, world.good_input("key-1"))
    assert blocked_reasons(world, world.good_input("key-2")) == ["approval_already_used"]


def test_same_key_with_a_different_body_is_already_used(world: ApprovalWorld) -> None:
    claim(world, world.good_input("key-1", address_checked=True))
    assert blocked_reasons(world, world.good_input("key-1", address_checked=False)) == [
        "approval_already_used"
    ]


@pytest.mark.parametrize("status", ["voided", "rejected"])
def test_spent_approvals_cannot_be_approved(world: ApprovalWorld, status: str) -> None:
    inp = world.good_input()
    with world.db.begin() as s:
        a = s.get(ApprovalRequest, world.approval_id)
        a.status = status
        a.reason = "not needed"
    assert blocked_reasons(world, inp) == ["approval_voided"]


def test_tampered_hash_is_content_changed(world: ApprovalWorld) -> None:
    assert blocked_reasons(world, world.good_input(content_hash="0" * 64)) == ["content_changed"]


def test_draft_edited_after_the_hash_was_shown_is_content_changed(world: ApprovalWorld) -> None:
    inp = world.good_input()
    with world.db.begin() as s:
        s.get(Draft, world.draft_id).subject = "Subject changed by someone"
    assert blocked_reasons(world, inp) == ["content_changed"]


def test_changed_contact_address_is_content_changed(world: ApprovalWorld) -> None:
    inp = world.good_input()
    with world.db.begin() as s:
        s.get(BuyerContact, world.contact_id).email = "someone.else@buyer.example.test"
    assert "content_changed" in blocked_reasons(world, inp)


def test_content_version_moved_after_the_request_blocks_and_marks_checks_stale(
    world: ApprovalWorld,
) -> None:
    inp = world.good_input()
    with (
        world.db.begin() as s
    ):  # a case content change (a value corrected) after approval was requested
        c = cs.get_case(s, world.owner, world.case_id)
        c.content_version += 1
    assert blocked_reasons(world, inp) == ["content_version_changed", "checks_stale"]


def test_caller_content_version_must_match(world: ApprovalWorld) -> None:
    assert blocked_reasons(world, world.good_input(case_content_version=99)) == [
        "content_version_changed"
    ]


def test_cited_value_that_is_no_longer_confirmed_blocks(world: ApprovalWorld) -> None:
    inp = world.good_input()
    with world.db.begin() as s:
        cv = s.execute(
            select(ConfirmedValue).where(
                ConfirmedValue.case_id == world.case_id,
                ConfirmedValue.field_key == "po.line.L1.quantity",
            )
        ).scalar_one()
        cv.status, cv.confirmed_by, cv.confirmed_at = "unconfirmed", None, None
    assert blocked_reasons(world, inp) == ["cited_value_unconfirmed"]


def test_contact_that_is_not_saved_for_the_buyer_blocks(world: ApprovalWorld) -> None:
    assert blocked_reasons(
        world, world.good_input(selected_contact_id=new_id(), content_hash="a" * 64)
    ) == ["contact_not_saved"]
    with world.db.begin() as s:  # a saved contact of a different buyer is not acceptable either
        from app.platform.models import AppUser, Workspace
        from tests.u1.factories import make_buyer, make_contact

        ws, owner = s.get(Workspace, world.workspace_id), s.get(AppUser, world.owner.user_id)
        stranger = make_contact(s, ws, make_buyer(s, ws), owner, email="x@other.example.test")
        stranger_id = stranger.contact_id
    assert blocked_reasons(
        world, world.good_input(selected_contact_id=stranger_id, content_hash="a" * 64)
    ) == ["contact_not_saved"]


def test_new_contact_needs_the_address_check_tick(world: ApprovalWorld) -> None:
    assert blocked_reasons(world, world.good_input(address_checked=False)) == [
        "contact_new_or_changed_unchecked"
    ]


def test_known_contact_does_not_need_the_tick(world: ApprovalWorld) -> None:
    mark_contact_known(world)
    result = claim(world, world.good_input(address_checked=False))
    assert result.replay is False


def test_several_reasons_are_reported_together(world: ApprovalWorld) -> None:
    reasons = blocked_reasons(
        world,
        world.good_input(content_hash="1" * 64, address_checked=False, case_content_version=50),
    )
    assert reasons == [
        "content_changed",
        "content_version_changed",
        "contact_new_or_changed_unchecked",
    ]


def test_nothing_changes_when_blocked(world: ApprovalWorld) -> None:
    blocked_reasons(world, world.good_input(address_checked=False))
    with world.db.begin() as s:
        assert s.get(ApprovalRequest, world.approval_id).status == "requested"
        assert cs.get_case(s, world.owner, world.case_id).send_marker == "none"


def test_contact_new_or_changed_rule(world: ApprovalWorld) -> None:
    with world.db.begin() as s:
        contact = s.get(BuyerContact, world.contact_id)
        assert contact_needs_address_check(s, contact) is True
    mark_contact_known(world)
    with world.db.begin() as s:
        contact = s.get(BuyerContact, world.contact_id)
        assert contact_needs_address_check(s, contact) is False
        contact.changed_at = NOW + timedelta(days=2)  # changed after the last successful send
        s.flush()
        assert contact_needs_address_check(s, contact) is True


def _race(
    world: ApprovalWorld, inputs: list[ApproveInput], monkeypatch: pytest.MonkeyPatch
) -> list[Any]:
    """Run claims in real threads; each waits at a barrier after reading the approval as 'requested'."""
    barrier = threading.Barrier(len(inputs), timeout=15)
    original = approve_module.message_hash

    def synced(session, draft, contact):  # noqa: ANN001
        value = original(session, draft, contact)
        barrier.wait()
        return value

    monkeypatch.setattr(approve_module, "message_hash", synced)
    outcomes: list[Any] = [None] * len(inputs)

    def work(i: int) -> None:
        try:
            with world.db.begin() as s:
                outcomes[i] = claim_approval(s, world.owner, inputs[i], now=lambda: NOW)
        except AppError as exc:
            outcomes[i] = exc

    threads = [threading.Thread(target=work, args=(i,)) for i in range(len(inputs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return outcomes


def test_two_concurrent_approvals_with_different_keys_exactly_one_wins(
    world: ApprovalWorld, monkeypatch
) -> None:
    a, b = world.good_input("key-a"), world.good_input("key-b")
    outcomes = _race(world, [a, b], monkeypatch)
    winners = [o for o in outcomes if not isinstance(o, AppError)]
    losers = [o for o in outcomes if isinstance(o, AppError)]
    assert len(winners) == 1 and len(losers) == 1
    assert losers[0].details["reasons"] == ["approval_already_used"]
    with world.db.begin() as s:
        assert cs.get_case(s, world.owner, world.case_id).send_marker == "pending"
        keys = s.get(ApprovalRequest, world.approval_id).idempotency_key
        assert keys in {"key-a", "key-b"}


def test_two_concurrent_approvals_with_the_same_key_claim_once(
    world: ApprovalWorld, monkeypatch
) -> None:
    inp = world.good_input("same-key")
    outcomes = _race(world, [inp, inp], monkeypatch)
    assert all(not isinstance(o, AppError) for o in outcomes)
    assert sorted(o.replay for o in outcomes) == [False, True]
