"""Step 6: audit write in the caller's transaction, allow-list guard, no text (BR10.1 to BR10.4)."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.audit.recorder import AUDIT_ACTIONS, AuditError, entries_for_test, record
from app.platform.context import WorkspaceContext, new_id
from app.platform.db import Database
from app.platform.models import Buyer
from tests.u1.factories import ctx_for, make_user, make_workspace

pytestmark = pytest.mark.db


@pytest.fixture()
def world(migrated_db: Database):
    with migrated_db.begin() as s:
        ws = make_workspace(s)
        user = make_user(s, ws)
        return ws, user, ctx_for(ws, user, request_id="req-audit-1")


def test_action_list_is_br10_4_plus_member_events() -> None:
    members = {
        "reset-requested",
        "reset-completed",
        "line-matched",
        "user-invited",
        "invite-accepted",
        "role-changed",
        "user-removed",
    }
    assert members <= AUDIT_ACTIONS
    assert len(AUDIT_ACTIONS - members) == 79
    assert {"sign-in-changed", "workspace-renamed"} <= AUDIT_ACTIONS
    assert {"workspace-closed", "workspace-restored"} <= AUDIT_ACTIONS
    assert {"source-added", "source-read", "source-daily-set", "source-removed"} <= AUDIT_ACTIONS
    assert {"payment-statement-ingested", "payment-statement-rechecked"} <= AUDIT_ACTIONS
    assert {"adjustment-recorded", "adjustment-removed"} <= AUDIT_ACTIONS
    assert {"vendor-created", "purchase-created"} <= AUDIT_ACTIONS
    assert {"quotation-added", "quotation-removed"} <= AUDIT_ACTIONS
    assert {"order-checked", "order-removed"} <= AUDIT_ACTIONS
    assert {"receipt-recorded", "receipt-removed"} <= AUDIT_ACTIONS
    assert {"sales-order-added", "sales-order-removed", "sales-order-planned"} <= AUDIT_ACTIONS
    assert {"sales-order-assigned", "materials-imported", "supplies-linked"} <= AUDIT_ACTIONS
    assert {"dispatch-recorded", "dispatch-delivered", "dispatch-removed"} <= AUDIT_ACTIONS
    assert {"stock-imported", "work-imported", "work-hours-set"} <= AUDIT_ACTIONS
    assert {"exception-resolved", "exception-reopened"} <= AUDIT_ACTIONS
    assert {"sign-up", "send-result", "state-changed", "approval-approved"} <= AUDIT_ACTIONS


def test_record_writes_in_the_callers_transaction(migrated_db: Database, world) -> None:
    ws, user, ctx = world
    case_ref = new_id()
    with migrated_db.begin() as s:
        entry_id = record(s, ctx, "buyer-created", ref=("buyer", case_ref))
    with migrated_db.begin() as s:
        (entry,) = [e for e in entries_for_test(s, ws.workspace_id) if e.audit_entry_id == entry_id]
        assert (entry.action, entry.outcome, entry.actor_id, entry.request_id) == (
            "buyer-created", "success", user.user_id, "req-audit-1",
        )  # fmt: skip
        assert (entry.ref_entity_type, entry.ref_entity_id) == ("buyer", case_ref)


def test_rollback_removes_the_entry_with_its_action(migrated_db: Database, world) -> None:
    ws, _user, ctx = world
    marker = new_id()
    with pytest.raises(RuntimeError), migrated_db.begin() as s:
        record(s, ctx, "case-created", ref=("case", marker))
        raise RuntimeError("action failed after the audit write")
    with migrated_db.begin() as s:
        assert marker not in {e.ref_entity_id for e in entries_for_test(s, ws.workspace_id)}


def test_failed_audit_write_fails_the_action(migrated_db: Database, world) -> None:
    ws, user, _ctx = world
    bad_ctx = WorkspaceContext(
        workspace_id=new_id(), user_id=user.user_id, role="owner", request_id="r"
    )
    name = f"Buyer {new_id()[:6]}"
    with pytest.raises(IntegrityError), migrated_db.begin() as s:
        s.add(Buyer(buyer_id=new_id(), workspace_id=ws.workspace_id, name=name))  # the action
        record(s, bad_ctx, "buyer-created")  # the audit write cannot succeed: unknown workspace
    with migrated_db.begin() as s:
        assert s.execute(select(Buyer).where(Buyer.name == name)).first() is None


@pytest.mark.parametrize(
    ("action", "outcome", "ref"),
    [
        ("made-up-action", "success", None),
        ("sign-in", "maybe", None),
        ("case-created", "success", ("case", "Invoice quantity 120 for PO-100")),  # text, not an id
        ("case-created", "success", ("note", new_id())),  # unknown entity type
    ],
)
def test_guard_refuses_text_and_unknown_names(
    migrated_db: Database, world, action, outcome, ref
) -> None:
    _ws, _user, ctx = world
    with migrated_db.begin() as s, pytest.raises(AuditError):
        record(s, ctx, action, outcome=outcome, ref=ref)


def test_entries_hold_no_marker_text(migrated_db: Database, world) -> None:
    ws, _user, ctx = world
    with migrated_db.begin() as s:
        for action in sorted(AUDIT_ACTIONS):
            record(s, ctx, action, ref=("case", new_id()))
    with migrated_db.begin() as s:
        rows = entries_for_test(s, ws.workspace_id)
        blob = " ".join(str(v) for e in rows for v in vars(e).values())
    assert len(rows) >= 27
    for marker in ("MARKER-GSTIN", "MARKER-QUOTE", "password", "token"):
        assert marker not in blob
