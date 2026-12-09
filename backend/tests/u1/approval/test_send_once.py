"""Step 10 (written first): send-once, hash recheck and the pending marker (BR8.1 to BR8.4, NFR10.x)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.approval.approve import claim_approval
from app.audit.recorder import entries_for_test
from app.case import service as cs
from app.delivery import send_once as so
from app.delivery.doubles import FailingMail, HangingMail
from app.delivery.mail import FileMailbox, read_mailbox
from app.delivery.send_once import SendRefused, send
from app.platform.db import Database
from app.platform.models import BuyerContact, Draft, SendAttempt
from tests.u1.approval.world import ApprovalWorld, build_snapshot, seed_approval
from tests.u1.factories import NOW

pytestmark = pytest.mark.db


@pytest.fixture()
def world(migrated_db: Database) -> ApprovalWorld:
    w = seed_approval(migrated_db)
    with w.db.begin() as s:  # T1: the approval is claimed and the marker is pending before any send
        claim_approval(s, w.owner, w.good_input(), now=lambda: NOW)
    return w


@pytest.fixture()
def mailbox(tmp_path: Path) -> FileMailbox:
    return FileMailbox(tmp_path / "mailbox")


def do_send(w: ApprovalWorld, mail, *, snapshot=None, digest=None, approver=None, timeout=5.0):
    snap, good = build_snapshot(w)
    return send(
        w.db, mail, w.owner,
        case_id=w.case_id, approval_id=w.approval_id, approver_user_id=approver or w.owner.user_id,
        content_hash=digest or good, snapshot=snapshot or snap, now=lambda: NOW, timeout_seconds=timeout,
    )  # fmt: skip


def attempts(w: ApprovalWorld) -> list[SendAttempt]:
    with w.db.begin() as s:
        return list(
            s.execute(select(SendAttempt).where(SendAttempt.approval_id == w.approval_id)).scalars()
        )


def test_successful_send_writes_attempt_audit_and_one_message(
    world: ApprovalWorld, mailbox: FileMailbox
) -> None:
    result = do_send(world, mailbox)
    assert result.status == "sent" and result.failure_reason is None and result.provider_message_id
    (attempt,) = attempts(world)
    assert (attempt.status, attempt.recipient_address) == ("sent", world.contact_email)
    assert attempt.provider_message_id == result.provider_message_id
    (message,) = read_mailbox(mailbox.root)
    assert (
        message["to"] == world.contact_email and message["subject"] == "Quantity differs on PO-100"
    )
    assert message["idempotencyKey"] == world.approval_id
    with world.db.begin() as s:
        actions = [e.action for e in entries_for_test(s, world.workspace_id)]
        assert "send-attempted" in actions and "send-result" in actions


def test_tampered_subject_is_refused_without_an_attempt(
    world: ApprovalWorld, mailbox: FileMailbox
) -> None:
    snap, good = build_snapshot(world, subject="Pay now to a new account")
    with pytest.raises(SendRefused) as err:
        do_send(world, mailbox, snapshot=snap, digest=good)
    assert err.value.reason == "hash_mismatch"
    assert attempts(world) == [] and read_mailbox(mailbox.root) == []


def test_contact_changed_after_approval_is_refused(
    world: ApprovalWorld, mailbox: FileMailbox
) -> None:
    snap, good = build_snapshot(world)
    with world.db.begin() as s:
        s.get(BuyerContact, world.contact_id).email = "changed@buyer.example.test"
    with pytest.raises(SendRefused) as err:
        do_send(world, mailbox, snapshot=snap, digest=good)
    assert err.value.reason == "hash_mismatch"
    assert read_mailbox(mailbox.root) == []


def test_recipient_must_be_a_saved_contact_of_the_buyer(
    world: ApprovalWorld, mailbox: FileMailbox
) -> None:
    snap, good = build_snapshot(world, recipient_contact_id="00000000-0000-0000-0000-000000000000")
    with pytest.raises(SendRefused) as err:
        do_send(world, mailbox, snapshot=snap, digest=good)
    assert err.value.reason == "recipient_not_saved"
    assert read_mailbox(mailbox.root) == []


def test_approver_must_be_an_owner(world: ApprovalWorld, mailbox: FileMailbox) -> None:
    with pytest.raises(SendRefused) as err:
        do_send(world, mailbox, approver=world.executive.user_id)
    assert err.value.reason == "approver_not_owner"
    assert attempts(world) == [] and read_mailbox(mailbox.root) == []


def test_at_most_one_attempt_per_approval(world: ApprovalWorld, mailbox: FileMailbox) -> None:
    do_send(world, mailbox)
    with pytest.raises(SendRefused) as err:
        do_send(world, mailbox)
    assert err.value.reason == "attempt_exists"
    assert len(attempts(world)) == 1 and len(read_mailbox(mailbox.root)) == 1


def test_provider_rejection_records_failed_and_sends_nothing(world: ApprovalWorld) -> None:
    result = do_send(world, FailingMail("rejected"))
    assert (result.status, result.failure_reason) == ("failed", "rejected")
    (attempt,) = attempts(world)
    assert attempt.status == "failed" and attempt.failure_reason == "rejected"


def test_provider_without_an_answer_records_unknown(world: ApprovalWorld) -> None:
    result = do_send(world, FailingMail("unknown"))
    assert (result.status, result.failure_reason) == ("unknown", "unknown")
    assert attempts(world)[0].status == "unknown"


def test_provider_timeout_gives_unknown_and_never_a_second_send(world: ApprovalWorld) -> None:
    hanging = HangingMail(seconds=1.0)
    result = do_send(world, hanging, timeout=0.1)
    assert (result.status, result.failure_reason) == ("unknown", "no_answer")
    assert attempts(world)[0].status == "unknown"
    with pytest.raises(SendRefused) as err:  # a retry is refused: nothing is ever sent twice
        do_send(world, hanging, timeout=0.1)
    assert err.value.reason == "attempt_exists"
    assert hanging.calls == 1


def test_unexpected_provider_exception_is_unknown_not_a_crash(world: ApprovalWorld) -> None:
    class Boom:
        def send_approved_message(self, **_kw):
            raise RuntimeError("provider exploded with PRIVATE-DETAIL")

    result = do_send(world, Boom())
    assert result.status == "unknown" and "PRIVATE-DETAIL" not in str(result)


def test_failed_outcome_write_leaves_the_attempt_pending_and_reports_unknown(
    world: ApprovalWorld, mailbox: FileMailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = so.record

    def flaky(session, ctx, action, **kw):  # noqa: ANN001
        if action == "send-result":
            raise OperationalError("insert", {}, Exception("connection lost"))
        return real(session, ctx, action, **kw)

    monkeypatch.setattr(so, "record", flaky)
    result = do_send(world, mailbox)
    assert result.status == "unknown" and result.failure_reason == "outcome_write_failed"
    assert (
        attempts(world)[0].status == "pending"
    )  # the message was sent, the outcome could not be saved
    assert len(read_mailbox(mailbox.root)) == 1


def test_crash_between_claim_and_attempt_leaves_a_pending_marker_that_is_listed(
    world: ApprovalWorld,
) -> None:
    """T1 committed, nothing else happened (process stopped): the case is locked, nothing is sent, and
    listStaleMarkers finds it once the marker is older than the limit (BR8.4)."""
    assert attempts(world) == []
    with world.db.begin() as s:
        case = cs.get_case(s, world.owner, world.case_id)
        assert (case.send_marker, case.state) == ("pending", "awaiting-approval")
        assert (
            cs.list_stale_markers(s, world.workspace_id, 10, now=lambda: NOW + timedelta(minutes=5))
            == []
        )
        stale = cs.list_stale_markers(
            s, world.workspace_id, 10, now=lambda: NOW + timedelta(minutes=11)
        )
        assert [(m.case_id, m.approval_id) for m in stale] == [(world.case_id, world.approval_id)]
        assert s.get(Draft, world.draft_id).status == "approved"
