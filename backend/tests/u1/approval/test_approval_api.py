"""Step 18: drafts and approval routes through the API, with the file mailbox as the mail provider."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.delivery.doubles import FailingMail
from app.delivery.mail import FileMailbox, read_mailbox
from app.platform.db import Database
from app.platform.models import ApprovalRequest, Case, Draft, SendAttempt
from app.settings import Settings
from tests.u1.apihelp import extracted_case, signed_in

pytestmark = pytest.mark.db


class Env:
    def __init__(self, owner, exec_, ws_id, db, settings, mailbox, case_id, buyer_id):
        self.owner, self.exec_, self.ws_id, self.db, self.settings = (
            owner,
            exec_,
            ws_id,
            db,
            settings,
        )
        self.mailbox, self.case_id, self.buyer_id = mailbox, case_id, buyer_id

    def case(self):
        return self.owner.get(f"/v1/cases/{self.case_id}").json()

    def add_contact(self, email="ana@globex.example.test", name="Ana"):
        r = self.owner.post(
            f"/v1/buyers/{self.buyer_id}/contacts", json={"name": name, "email": email}
        )
        assert r.status_code == 201, r.text
        return r.json()["contactId"]

    def draft(self, contact_id=None):
        exc = self.owner.get(f"/v1/cases/{self.case_id}/exceptions").json()["items"][0][
            "exceptionId"
        ]
        body = {"exceptionIds": [exc]}
        if contact_id:
            body["proposedContactId"] = contact_id
        r = self.owner.post(f"/v1/cases/{self.case_id}/drafts", json=body)
        assert r.status_code == 201, r.text
        return r.json()

    def request(self, draft_id):
        r = self.exec_.post(f"/v1/drafts/{draft_id}/approval-requests")
        assert r.status_code == 201, r.text
        return r.json()

    def approve_body(self, approval_id, contact_id, *, checked=True):
        p = self.owner.get(f"/v1/approvals/{approval_id}", params={"contactId": contact_id}).json()
        return {
            "selectedContactId": contact_id,
            "contentHash": p["contentHash"],
            "caseContentVersion": p["caseContentVersion"],
            "addressChecked": checked,
        }


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    mailbox = FileMailbox(tmp_path / "mail-out")
    owner, ws_id, db = signed_in(
        settings, migrated_db, tmp_path, "owner@acme.example.test", mail=mailbox
    )
    exec_, _, _ = signed_in(
        settings,
        db,
        tmp_path,
        "exec@acme.example.test",
        role="accounts-executive",
        workspace_id=ws_id,
        mail=mailbox,
    )
    case = extracted_case(owner, db, settings)
    cid = case["caseId"]
    for key in ("po.line.L1.quantity", "invoice.line.L1.quantity"):
        owner.put(f"/v1/cases/{cid}/values/{key}", json={"action": "confirm", "valueVersion": 1})
    assert owner.post(f"/v1/cases/{cid}/checks").status_code == 200
    return Env(owner, exec_, ws_id, db, settings, mailbox, cid, case["buyerId"])


def test_create_draft_is_built_from_cited_statements(env: Env) -> None:
    draft = env.draft()
    assert (
        draft["status"] == "draft"
        and draft["draftVersion"] == 1
        and draft["attachmentDocumentIds"] == []
    )
    assert (
        "100" in draft["body"]
        and "120" in draft["body"]
        and draft["subject"].startswith("Query on PO-100")
    )
    assert {c["quotedText"] for c in draft["citations"]} == {
        "Quantity: 100 units",
        "Quantity: 120 units",
    }
    assert (
        env.owner.get(f"/v1/cases/{env.case_id}/drafts").json()["items"][0]["draftId"]
        == draft["draftId"]
    )


def test_create_draft_refusals(env: Env) -> None:
    c = f"/v1/cases/{env.case_id}/drafts"
    assert env.owner.post(c, json={"exceptionIds": []}).status_code == 422
    assert env.owner.post(c, json={"exceptionIds": ["nope"]}).status_code == 404
    exc = env.owner.get(f"/v1/cases/{env.case_id}/exceptions").json()["items"][0]["exceptionId"]
    assert (
        env.owner.post(c, json={"exceptionIds": [exc], "proposedContactId": "nope"}).json()[
            "error"
        ]["details"]["reason"]
        == "contact_not_saved"
    )
    env.owner.put(
        f"/v1/cases/{env.case_id}/values/invoice.line.L1.quantity",
        json={"action": "correct", "value": "100", "valueVersion": 2},
    )
    stale = env.owner.post(c, json={"exceptionIds": [exc]})
    assert (
        stale.status_code == 409
        and stale.json()["error"]["details"]["reason"] == "checks_not_complete"
    )


def test_a_resolved_exception_cannot_be_cited_until_reopened(env: Env) -> None:
    c = f"/v1/cases/{env.case_id}/drafts"
    exc = env.owner.get(f"/v1/cases/{env.case_id}/exceptions").json()["items"][0]["exceptionId"]
    resolution = f"/v1/exceptions/{exc}/resolution"
    assert env.owner.put(resolution, json={"outcome": "buyer-accepted"}).status_code == 200
    refused = env.owner.post(c, json={"exceptionIds": [exc]})
    assert refused.status_code == 422
    assert refused.json()["error"]["details"]["fields"] == ["exceptionIds"]
    assert env.owner.delete(resolution).status_code == 200
    assert env.owner.post(c, json={"exceptionIds": [exc]}).status_code == 201


def test_draft_without_a_cited_statement_is_refused(env: Env) -> None:
    from app.platform.models import ExplanationStatement

    with env.db.begin() as s:
        for st in s.execute(select(ExplanationStatement)).scalars():
            s.delete(st)
    exc = env.owner.get(f"/v1/cases/{env.case_id}/exceptions").json()["items"][0]["exceptionId"]
    r = env.owner.post(f"/v1/cases/{env.case_id}/drafts", json={"exceptionIds": [exc]})
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "no_cited_statement"


def test_edit_draft_checks_version_and_validates(env: Env) -> None:
    draft = env.draft()
    url = f"/v1/drafts/{draft['draftId']}"
    ok = env.owner.put(
        url, json={"subject": " New subject ", "body": "New body", "draftVersion": 1}
    )
    assert (
        ok.status_code == 200
        and ok.json()["subject"] == "New subject"
        and ok.json()["draftVersion"] == 2
    )
    stale = env.owner.put(url, json={"subject": "x", "body": "y", "draftVersion": 1})
    assert (
        stale.status_code == 409
        and stale.json()["error"]["details"]["currentValue"]["subject"] == "New subject"
    )
    assert (
        env.owner.put(url, json={"subject": " ", "body": "y", "draftVersion": 2}).status_code == 422
    )
    assert (
        env.owner.put(url, json={"subject": "x", "body": " ", "draftVersion": 2}).status_code == 422
    )
    assert (
        env.owner.put(
            url, json={"subject": "x", "body": "y", "draftVersion": 2, "proposedContactId": "nope"}
        ).status_code
        == 409
    )
    assert (
        env.owner.put(
            "/v1/drafts/nope", json={"subject": "x", "body": "y", "draftVersion": 1}
        ).status_code
        == 404
    )


def test_request_approval_moves_the_case_and_lists_for_the_owner(env: Env) -> None:
    draft = env.draft()
    approval = env.request(draft["draftId"])
    assert (
        approval["status"] == "requested"
        and approval["sendResult"] == "none"
        and approval["caseNumber"] == "C-0001"
    )
    assert env.case()["state"] == "awaiting-approval"
    assert env.owner.get("/v1/approvals").json()["items"][0]["approvalId"] == approval["approvalId"]
    assert env.exec_.get("/v1/approvals").status_code == 403
    again = env.exec_.post(f"/v1/drafts/{draft['draftId']}/approval-requests")
    assert again.status_code == 409


def test_edit_voids_the_open_approval_and_returns_to_checks_complete(env: Env) -> None:
    draft = env.draft()
    approval = env.request(draft["draftId"])
    r = env.owner.put(
        f"/v1/drafts/{draft['draftId']}",
        json={"subject": "Changed", "body": "Changed body", "draftVersion": 1},
    )
    assert r.status_code == 200 and r.json()["status"] == "draft"
    assert env.case()["state"] == "checks-complete"
    with env.db.begin() as s:
        assert s.get(ApprovalRequest, approval["approvalId"]).status == "voided"
    again = env.owner.post(
        f"/v1/approvals/{approval['approvalId']}/approve",
        json=env.approve_body(approval["approvalId"], env.add_contact()),
        headers={"Idempotency-Key": "k"},
    )
    assert again.status_code == 409 and again.json()["error"]["details"]["reasons"] == [
        "approval_voided"
    ]
    assert env.request(draft["draftId"])["status"] == "requested"  # a fresh request is allowed


def test_request_needs_fresh_checks(env: Env) -> None:
    draft = env.draft()
    env.owner.put(
        f"/v1/cases/{env.case_id}/values/invoice.line.L1.quantity",
        json={"action": "correct", "value": "100", "valueVersion": 2},
    )
    r = env.exec_.post(f"/v1/drafts/{draft['draftId']}/approval-requests")
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "checks_stale"


def test_preview_contact_rules_and_warnings(env: Env) -> None:
    draft = env.draft()
    approval = env.request(draft["draftId"])
    url = f"/v1/approvals/{approval['approvalId']}"
    none_yet = env.owner.get(url).json()
    assert (
        none_yet["selectedContactId"] is None
        and none_yet["candidateContacts"] == []
        and none_yet["contentHash"] == ""
    )
    ana = env.add_contact()
    only = env.owner.get(url).json()
    assert only["selectedContactId"] == ana  # the buyer's only saved contact
    assert only["warnings"] == [
        {"code": "contact_new_or_changed", "effect": "informs", "requiresAddressCheck": True}
    ]
    assert only["candidateContacts"][0]["isNewOrChanged"] is True
    bo = env.add_contact("bo@globex.example.test", "Bo")
    assert env.owner.get(url).json()["selectedContactId"] is None  # two contacts, none proposed
    chosen = env.owner.get(url, params={"contactId": bo}).json()
    assert chosen["selectedContactId"] == bo and len(chosen["contentHash"]) == 64
    other_hash = env.owner.get(url, params={"contactId": ana}).json()["contentHash"]
    assert other_hash != chosen["contentHash"]  # the hash covers the recipient
    bad = env.owner.get(url, params={"contactId": "nope"})
    assert bad.status_code == 409 and bad.json()["error"]["details"]["reasons"] == [
        "contact_not_saved"
    ]
    assert (
        env.exec_.get(url).status_code == 403
        and env.owner.get("/v1/approvals/nope").status_code == 404
    )


def test_preview_warns_when_checks_are_stale_or_value_unconfirmed(env: Env) -> None:
    approval = env.request(env.draft()["draftId"])
    env.add_contact()
    env.owner.put(
        f"/v1/cases/{env.case_id}/values/po.line.L1.quantity",
        json={"action": "correct", "value": "99", "valueVersion": 2},
    )
    codes = {
        w["code"]: w["effect"]
        for w in env.owner.get(f"/v1/approvals/{approval['approvalId']}").json()["warnings"]
    }
    assert codes["checks_stale"] == "blocks" and codes["content_changed"] == "withdraws"
    with env.db.begin() as s:
        from app.platform.models import ConfirmedValue

        cv = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "po.line.L1.quantity")
        ).scalar_one()
        cv.status, cv.confirmed_by, cv.confirmed_at = "unconfirmed", None, None
    codes = {
        w["code"]
        for w in env.owner.get(f"/v1/approvals/{approval['approvalId']}").json()["warnings"]
    }
    assert "cited_value_unconfirmed" in codes


def test_approve_sends_one_message_and_a_repeat_returns_the_first_result(env: Env) -> None:
    contact = env.add_contact()
    exception_id = env.owner.get(f"/v1/cases/{env.case_id}/exceptions").json()["items"][0][
        "exceptionId"
    ]
    approval = env.request(env.draft(contact)["draftId"])
    aid = approval["approvalId"]
    body = env.approve_body(aid, contact)
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve", json=body, headers={"Idempotency-Key": "key-1"}
    )
    assert (
        r.status_code == 202
        and r.json()["status"] == "approved"
        and r.json()["sendResult"] == "sent"
    )
    (message,) = read_mailbox(env.mailbox.root.parent / "mail-out")
    assert (
        message["to"] == "ana@globex.example.test"
        and "Quantity" in message["body"]
        or "100" in message["body"]
    )
    assert env.case()["state"] == "sent" and env.case()["sendMarker"] == "none"
    exc = env.owner.get(f"/v1/cases/{env.case_id}/exceptions").json()["items"][0]
    assert exc["exceptionId"] == exception_id
    assert exc["status"] == "addressed" and exc["resolutionOutcome"] == "follow-up-sent"
    again = env.owner.post(
        f"/v1/approvals/{aid}/approve", json=body, headers={"Idempotency-Key": "key-1"}
    )
    assert again.status_code == 202 and again.json()["sendResult"] == "sent"
    assert len(read_mailbox(env.mailbox.root)) == 1
    other_key = env.owner.post(
        f"/v1/approvals/{aid}/approve", json=body, headers={"Idempotency-Key": "key-2"}
    )
    assert other_key.status_code == 409 and other_key.json()["error"]["details"]["reasons"] == [
        "approval_already_used"
    ]
    with env.db.begin() as s:
        assert len(s.execute(select(SendAttempt)).scalars().all()) == 1
        actions = [e.action for e in entries_for_test(s, env.ws_id)]
        assert {
            "approval-requested",
            "approval-approved",
            "send-attempted",
            "send-result",
            "exception-addressed",
        } <= set(actions)


def test_approve_is_owner_only_and_audited(env: Env) -> None:
    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]
    r = env.exec_.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 403
    assert read_mailbox(env.mailbox.root) == []
    with env.db.begin() as s:
        assert "authorization-refused" in [e.action for e in entries_for_test(s, env.ws_id)]
    assert env.exec_.post(f"/v1/approvals/{aid}/reject", json={"reason": "no"}).status_code == 403


def test_approve_requires_the_key_the_hash_and_the_address_tick(env: Env) -> None:
    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]
    good = env.approve_body(aid, contact)
    assert env.owner.post(f"/v1/approvals/{aid}/approve", json=good).status_code == 422
    tampered = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json={**good, "contentHash": "0" * 64},
        headers={"Idempotency-Key": "a"},
    )
    assert tampered.json()["error"]["details"]["reasons"] == ["content_changed"]
    unchecked = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json={**good, "addressChecked": False},
        headers={"Idempotency-Key": "b"},
    )
    assert unchecked.json()["error"]["details"]["reasons"] == ["contact_new_or_changed_unchecked"]
    assert read_mailbox(env.mailbox.root) == [] and env.case()["sendMarker"] == "none"


def test_provider_failure_returns_to_checks_complete_and_allows_a_new_request(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    aid = env.request(draft["draftId"])["approvalId"]
    env.owner.app.state.mail = FailingMail("rejected")
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert (
        r.status_code == 202
        and r.json()["sendResult"] == "failed"
        and r.json()["failureReason"] == "rejected"
    )
    assert env.case()["state"] == "checks-complete" and env.case()["sendMarker"] == "none"
    assert env.request(draft["draftId"])["status"] == "requested"


def test_provider_without_an_answer_leaves_the_marker_unknown(env: Env) -> None:
    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]
    env.owner.app.state.mail = FailingMail("unknown")
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.json()["sendResult"] == "unknown"
    case = env.case()
    assert case["sendMarker"] == "unknown" and case["state"] == "awaiting-approval"


def test_failed_outcome_write_leaves_the_marker_pending(env: Env, monkeypatch) -> None:
    from app.approval import send_flow
    from app.platform.errors import AppError

    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]

    def broken(*_a, **_k):
        raise AppError("conflict", "x")

    monkeypatch.setattr(send_flow.case_service, "record_send_outcome", broken)
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 202 and r.json()["sendResult"] == "sent"
    assert env.case()["sendMarker"] == "pending"  # the sweeper will mark it unknown (BR8.4)
    assert len(read_mailbox(env.mailbox.root)) == 1


def test_send_refused_after_the_claim_is_reported(env: Env, monkeypatch) -> None:
    from app.approval import send_flow
    from app.delivery.send_once import SendRefused

    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]

    def refuse(*_a, **_k):
        raise SendRefused("hash_mismatch")

    monkeypatch.setattr(send_flow, "send", refuse)
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 409 and r.json()["error"]["details"]["reasons"] == ["content_changed"]
    monkeypatch.setattr(
        send_flow, "send", lambda *_a, **_k: (_ for _ in ()).throw(SendRefused("attempt_exists"))
    )
    r2 = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r2.status_code in (202, 409)


def test_reject_returns_to_checks_complete_with_the_reason(env: Env) -> None:
    draft = env.draft()
    aid = env.request(draft["draftId"])["approvalId"]
    assert env.owner.post(f"/v1/approvals/{aid}/reject", json={"reason": "  "}).status_code == 422
    r = env.owner.post(f"/v1/approvals/{aid}/reject", json={"reason": "Wrong contact"})
    assert r.status_code == 200 and r.json()["status"] == "rejected"
    assert env.case()["state"] == "checks-complete"
    with env.db.begin() as s:
        a = s.get(ApprovalRequest, aid)
        assert (a.reason, a.decided_by is not None, s.get(Draft, draft["draftId"]).status) == (
            "Wrong contact",
            True,
            "rejected",
        )
        assert "approval-rejected" in [e.action for e in entries_for_test(s, env.ws_id)]
    again = env.owner.post(f"/v1/approvals/{aid}/reject", json={"reason": "again"})
    assert again.status_code == 409 and again.json()["error"]["details"]["reasons"] == [
        "approval_voided"
    ]
    assert (
        env.owner.put(
            f"/v1/drafts/{draft['draftId']}", json={"subject": "s", "body": "b", "draftVersion": 1}
        ).json()["status"]
        == "draft"
    )


def test_reject_after_approval_is_already_used(env: Env) -> None:
    contact = env.add_contact()
    aid = env.request(env.draft(contact)["draftId"])["approvalId"]
    env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    r = env.owner.post(f"/v1/approvals/{aid}/reject", json={"reason": "late"})
    assert r.json()["error"]["details"]["reasons"] == ["approval_already_used"]


def test_approved_draft_cannot_be_edited(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    aid = env.request(draft["draftId"])["approvalId"]
    env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    r = env.owner.put(
        f"/v1/drafts/{draft['draftId']}", json={"subject": "s", "body": "b", "draftVersion": 2}
    )
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "draft_not_editable"


def test_other_workspace_cannot_reach_drafts_or_approvals(env: Env, tmp_path) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    aid = env.request(draft["draftId"])["approvalId"]
    other, _, _ = signed_in(
        env.settings, env.db, tmp_path, "intruder@globex.example.test", "Intruder"
    )
    assert other.get(f"/v1/cases/{env.case_id}/drafts").status_code == 404
    assert (
        other.put(
            f"/v1/drafts/{draft['draftId']}", json={"subject": "s", "body": "b", "draftVersion": 1}
        ).status_code
        == 404
    )
    assert other.post(f"/v1/drafts/{draft['draftId']}/approval-requests").status_code == 404
    assert other.get(f"/v1/approvals/{aid}").status_code == 404
    assert other.post(f"/v1/approvals/{aid}/reject", json={"reason": "x"}).status_code == 404
    assert (
        other.post(
            f"/v1/approvals/{aid}/approve",
            json={"selectedContactId": contact, "contentHash": "0" * 64, "caseContentVersion": 1},
            headers={"Idempotency-Key": "k"},
        ).status_code
        == 404
    )
    assert other.get("/v1/approvals").json()["items"] == []
    _ = Case


# --- R-04: the send snapshot carries the draft's attachments, so claim and send hashes agree -----


def _attach(env: Env, draft_id: str, attachment_ids: list[str]) -> None:
    with env.db.begin() as s:
        draft = s.get(Draft, draft_id)
        assert draft is not None
        draft.attachment_document_ids = attachment_ids


def _case_document_ids(env: Env) -> list[str]:
    from app.platform.models import Document

    with env.db.begin() as s:
        return list(
            s.execute(select(Document.document_id).where(Document.case_id == env.case_id)).scalars()
        )


def test_r04_draft_with_attachments_has_equal_claim_and_send_hashes(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    (chosen, *_) = env.case()["documents"]
    _attach(env, draft["draftId"], [chosen["documentId"]])
    aid = env.request(draft["draftId"])["approvalId"]
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 202 and r.json()["sendResult"] == "sent", r.text
    (message,) = read_mailbox(env.mailbox.root)
    assert message["attachments"] == [chosen["name"]]
    with env.db.begin() as s:
        assert [a.status for a in s.execute(select(SendAttempt)).scalars()] == ["sent"]


def test_r04_unresolved_attachment_fails_closed_and_sends_nothing(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    _attach(env, draft["draftId"], ["no-such-document"])
    aid = env.request(draft["draftId"])["approvalId"]
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 409 and r.json()["error"]["details"]["reasons"] == ["content_changed"]
    assert read_mailbox(env.mailbox.root) == []
    with env.db.begin() as s:
        assert s.execute(select(SendAttempt)).scalars().all() == []
        approval = s.get(ApprovalRequest, aid)
        assert approval is not None and approval.status == "requested"
    assert env.case()["state"] == "awaiting-approval"


def test_r04_attachment_of_another_case_is_refused(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    from app.platform.models import Document
    from tests.u1.apihelp import PO_LINES, build_pdf, new_case

    other_case = new_case(env.owner, "PO-200")  # a second case with its own document
    uploaded = env.owner.post(
        f"/v1/cases/{other_case['caseId']}/documents",
        files=[("files", ("po.pdf", build_pdf(PO_LINES), "application/pdf"))],
        data={"documentType": "po"},
    )
    assert uploaded.json()["accepted"], uploaded.text

    with env.db.begin() as s:
        foreign = (
            s.execute(select(Document.document_id).where(Document.case_id == other_case["caseId"]))
            .scalars()
            .first()
        )
    assert foreign is not None
    _attach(env, draft["draftId"], [foreign])
    aid = env.request(draft["draftId"])["approvalId"]
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.status_code == 409 and read_mailbox(env.mailbox.root) == []


# --- choosing attachments (FR10.3) ---------------------------------------------------------------


def _edit(env: Env, draft: dict, ids: list[str] | None = None, **over):
    body = {"subject": draft["subject"], "body": draft["body"], "draftVersion": 1, **over}
    if ids is not None:
        body["attachmentDocumentIds"] = ids
    return env.exec_.put(f"/v1/drafts/{draft['draftId']}", json=body)


def test_chosen_documents_are_shown_to_the_owner_and_sent(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    first, second = _case_document_ids(env)[:2]
    saved = _edit(env, draft, [second, first, second], proposedContactId=contact)
    assert saved.status_code == 200 and saved.json()["attachmentDocumentIds"] == [second, first]
    aid = env.request(draft["draftId"])["approvalId"]
    shown = env.owner.get(f"/v1/approvals/{aid}").json()["attachments"]
    assert [a["documentId"] for a in shown] == [second, first]
    assert all(a["name"] and a["sizeBytes"] > 0 and len(a["contentHash"]) == 64 for a in shown)
    r = env.owner.post(
        f"/v1/approvals/{aid}/approve",
        json=env.approve_body(aid, contact),
        headers={"Idempotency-Key": "k"},
    )
    assert r.json()["sendResult"] == "sent"
    (message,) = read_mailbox(env.mailbox.root)
    assert message["attachments"] == [a["name"] for a in shown]


def test_attachments_left_out_of_an_edit_stay_and_an_empty_list_removes_them(env: Env) -> None:
    draft = env.draft()
    (one, *_) = _case_document_ids(env)
    assert _edit(env, draft, [one]).status_code == 200
    kept = _edit(env, draft, None, draftVersion=2)
    assert kept.json()["attachmentDocumentIds"] == [one]
    assert _edit(env, draft, [], draftVersion=3).json()["attachmentDocumentIds"] == []


def test_changing_the_attachments_withdraws_an_open_request(env: Env) -> None:
    draft = env.draft(env.add_contact())
    aid = env.request(draft["draftId"])["approvalId"]
    assert _edit(env, draft, _case_document_ids(env)[:1]).status_code == 200
    with env.db.begin() as s:
        assert s.get(ApprovalRequest, aid).status == "voided"
    assert env.case()["state"] == "checks-complete"


def test_refused_attachments(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.approval import attachments

    draft, ids = env.draft(), _case_document_ids(env)
    assert _edit(env, draft, ["no-such-document"]).status_code == 422
    assert _edit(env, draft, [f"d{i}" for i in range(6)]).status_code == 422
    assert _edit(env, draft, ["x" * 37]).status_code == 422
    monkeypatch.setattr(attachments, "MAX_TOTAL_BYTES", 10)
    refused = _edit(env, draft, ids[:1])
    assert refused.status_code == 422 and "15 MB" in refused.text
    listed = env.owner.get(f"/v1/cases/{env.case_id}/drafts").json()["items"][0]
    assert listed["attachmentDocumentIds"] == [] and listed["draftVersion"] == 1


def test_an_attachment_that_cannot_be_read_stops_the_send(env: Env, tmp_path: Path) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    (one, *_) = _case_document_ids(env)
    _edit(env, draft, [one], proposedContactId=contact)
    aid = env.request(draft["draftId"])["approvalId"]
    body = env.approve_body(aid, contact)
    (stored,) = Path(env.settings.document_root).glob(f"*/{one}.bin")
    stored.write_bytes(b"damaged" * 10)
    r = env.owner.post(f"/v1/approvals/{aid}/approve", json=body, headers={"Idempotency-Key": "k"})
    assert r.status_code == 409 and r.json()["error"]["details"]["reasons"] == ["content_changed"]
    assert read_mailbox(env.mailbox.root) == []
    assert env.case()["state"] == "awaiting-approval"  # nothing was claimed or sent


def test_the_owner_is_told_when_an_attachment_is_gone(env: Env) -> None:
    contact = env.add_contact()
    draft = env.draft(contact)
    _attach(env, draft["draftId"], ["no-such-document"])
    aid = env.request(draft["draftId"])["approvalId"]
    shown = env.owner.get(f"/v1/approvals/{aid}").json()
    assert shown["attachments"] == []
    assert {"code": "content_changed", "effect": "withdraws"} in shown["warnings"]
