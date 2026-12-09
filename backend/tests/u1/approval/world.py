"""A case that is awaiting approval, built through the real services, for the approval and send tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import select

from app.approval.approve import ApproveInput, message_hash
from app.case import service as cs
from app.platform.context import WorkspaceContext, new_id
from app.platform.db import Database
from app.platform.models import (
    ApprovalRequest,
    Buyer,
    BuyerContact,
    Draft,
    ExplanationStatement,
    SendAttempt,
)
from app.rules.check_run import run_checks
from tests.u1.factories import (
    NOW,
    ctx_for,
    make_contact,
    make_user,
    make_workspace,
    seed_reviewed_case,
)


@dataclass
class ApprovalWorld:
    db: Database
    owner: WorkspaceContext
    executive: WorkspaceContext
    workspace_id: str
    case_id: str
    buyer_id: str
    draft_id: str
    approval_id: str
    contact_id: str
    contact_email: str

    def good_input(
        self,
        key: str = "key-1",
        *,
        address_checked: bool = True,
        contact_id: str | None = None,
        **over: Any,
    ) -> ApproveInput:
        with self.db.begin() as s:
            draft = s.get(Draft, self.draft_id)
            contact = s.get(BuyerContact, contact_id or self.contact_id)
            case = cs.get_case(s, self.owner, self.case_id)
            digest = message_hash(s, draft, contact) if contact is not None else "x"
            values: dict[str, Any] = {
                "approval_id": self.approval_id,
                "idempotency_key": key,
                "selected_contact_id": contact_id or self.contact_id,
                "content_hash": digest,
                "case_content_version": case.content_version,
                "address_checked": address_checked,
            }
        values.update(over)
        return ApproveInput(**values)


def seed_approval(db: Database, *, request: bool = True) -> ApprovalWorld:
    with db.begin() as s:
        ws = make_workspace(s)
        owner = make_user(s, ws)
        executive = make_user(s, ws, role="accounts-executive")
        case = seed_reviewed_case(s, ws, owner)
        buyer = s.get(Buyer, case.buyer_id)
        contact = make_contact(s, ws, buyer, owner, email=f"ap-{new_id()[:6]}@buyer.example.test")
        ctx = ctx_for(ws, owner)
        out = run_checks(s, ctx, case.case_id)
        statement = s.execute(
            select(ExplanationStatement).where(
                ExplanationStatement.exception_id == out.exceptions[0].exception_id
            )
        ).scalar_one()
        draft = Draft(
            draft_id=new_id(), workspace_id=ws.workspace_id, case_id=case.case_id,
            exception_ids=[out.exceptions[0].exception_id], subject="Quantity differs on PO-100",
            body=f"{statement.text}\nPlease confirm the correct quantity.", citations=statement.source_refs,
            attachment_document_ids=[], proposed_contact_id=contact.contact_id, status="draft", version=1,
            created_by=owner.user_id, created_at=NOW, updated_at=NOW,
        )  # fmt: skip
        s.add(draft)
        s.flush()
        approval = ApprovalRequest(
            approval_id=new_id(), workspace_id=ws.workspace_id, draft_id=draft.draft_id,
            case_content_version=case.content_version, status="requested", requested_by=owner.user_id,
            requested_at=NOW,
        )  # fmt: skip
        s.add(approval)
        s.flush()
        if request:
            draft.status = "approval-requested"
            cs.request_transition(s, ctx, case.case_id, "request-approval", case.version)
        return ApprovalWorld(
            db=db, owner=ctx, executive=ctx_for(ws, executive), workspace_id=ws.workspace_id,
            case_id=case.case_id, buyer_id=buyer.buyer_id, draft_id=draft.draft_id,
            approval_id=approval.approval_id, contact_id=contact.contact_id, contact_email=contact.email,
        )  # fmt: skip


def build_snapshot(world: ApprovalWorld, **over: Any):
    """The message snapshot DraftApproval passes to EmailDelivery.send (C6), plus its hash."""
    from app.delivery.send_once import MessageSnapshot

    with world.db.begin() as s:
        draft = s.get(Draft, world.draft_id)
        contact = s.get(BuyerContact, world.contact_id)
        digest = message_hash(s, draft, contact)
        values: dict[str, Any] = {
            "subject": draft.subject,
            "body": draft.body,
            "attachments": [],
            "citations": list(draft.citations),
            "recipient_contact_id": contact.contact_id,
        }
    values.update(over)
    return MessageSnapshot(**values), digest


def mark_contact_known(world: ApprovalWorld) -> None:
    """Give the contact an earlier successful send, so it is no longer new or changed (BR7.5)."""
    with world.db.begin() as s:
        old_draft = Draft(
            draft_id=new_id(), workspace_id=world.workspace_id, case_id=world.case_id, exception_ids=["e"],
            subject="old", body="old", citations=[], attachment_document_ids=[], status="approved", version=1,
            created_by=world.owner.user_id or "", created_at=NOW, updated_at=NOW,
        )  # fmt: skip
        s.add(old_draft)
        s.flush()
        old = ApprovalRequest(
            approval_id=new_id(), workspace_id=world.workspace_id, draft_id=old_draft.draft_id,
            case_content_version=0, status="voided", requested_by=world.owner.user_id or "", requested_at=NOW,
        )  # fmt: skip
        s.add(old)
        s.flush()
        s.add(
            SendAttempt(
                send_attempt_id=new_id(),
                workspace_id=world.workspace_id,
                case_id=world.case_id,
                approval_id=old.approval_id,
                recipient_address=world.contact_email,
                status="sent",
                attempted_at=NOW + timedelta(days=1),
            )  # fmt: skip
        )
