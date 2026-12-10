"""The approve claim, transaction T1 (BR7.4 to BR7.7, NFR10.1).

One transaction checks everything still matches and then wins an atomic compare-and-set
(requested to approved) that succeeds for exactly one caller, stores the idempotency key and body
digest, and sets the case's send marker to pending. It commits before any provider call; the send
itself is ``delivery.send_once`` (BR8). A repeat of the same key and body returns the first result;
a different key loses with ``approval_already_used``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.approval.binding import body_digest, content_hash
from app.audit.recorder import record
from app.case import service as case_service
from app.exceptions.service import latest_run
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import rows_changed, scoped
from app.platform.errors import approval_blocked, forbidden, validation_failed
from app.platform.models import (
    ApprovalRequest,
    Buyer,
    BuyerContact,
    Case,
    CaseException,
    CheckResult,
    ConfirmedValue,
    Document,
    Draft,
    SendAttempt,
)
from app.rules.check_run import is_stale
from app.rules.fields import is_money_affecting
from app.rules.full_checks import input_keys
from app.values.readiness import CONFIRMED_STATUSES


@dataclass(frozen=True)
class ApproveInput:
    approval_id: str
    idempotency_key: str
    selected_contact_id: str
    content_hash: str
    case_content_version: int
    address_checked: bool

    def body(self) -> dict[str, Any]:
        return {
            "selectedContactId": self.selected_contact_id,
            "contentHash": self.content_hash,
            "caseContentVersion": self.case_content_version,
            "addressChecked": self.address_checked,
        }


@dataclass(frozen=True)
class Claim:
    approval: ApprovalRequest
    case: Case
    draft: Draft
    contact: BuyerContact
    replay: bool


def message_hash(session: Session, draft: Draft, contact: BuyerContact) -> str:
    """The content hash for the draft as it stands now, for one recipient (BR7.4)."""
    attachments = [
        d.content_hash
        for d in session.execute(
            select(Document).where(Document.document_id.in_(draft.attachment_document_ids))
        ).scalars()
    ]
    return content_hash(
        subject=draft.subject,
        body=draft.body,
        attachment_hashes=attachments,
        citations=draft.citations,
        recipient=contact.email,
    )


def contact_needs_address_check(session: Session, contact: BuyerContact) -> bool:
    """BR7.5: new or changed when no successful send to the address exists after its latest change."""
    since = max(t for t in (contact.added_at, contact.changed_at) if t is not None)
    earlier_send = session.execute(
        select(SendAttempt.send_attempt_id)
        .where(
            SendAttempt.workspace_id == contact.workspace_id,
            SendAttempt.recipient_address == contact.email,
            SendAttempt.status == "sent",
            SendAttempt.attempted_at > since,
        )
        .limit(1)
    ).first()
    return earlier_send is None


def _saved_contact(
    session: Session, ctx: WorkspaceContext, contact_id: str, case: Case
) -> BuyerContact | None:
    contact = scoped(session, ctx, BuyerContact, "contact_id").get(contact_id)
    buyer = scoped(session, ctx, Buyer, "buyer_id").get(case.buyer_id)
    if contact is None or buyer is None or contact.buyer_id != buyer.buyer_id:
        return None
    return contact


def _cited_values_confirmed(
    session: Session, ctx: WorkspaceContext, draft: Draft, case: Case
) -> bool:
    results = session.execute(
        select(CheckResult.rule_id, CheckResult.line_ref)
        .join(CaseException, CaseException.check_result_id == CheckResult.check_result_id)
        .where(
            CaseException.workspace_id == ctx.workspace_id,
            CaseException.exception_id.in_(draft.exception_ids),
        )
    ).all()
    keys = {
        key
        for rule_id, line_ref in results
        for key in input_keys(rule_id, line_ref)
        if is_money_affecting(key)
    }
    statuses = {
        v.field_key: v.status
        for v in session.execute(
            select(ConfirmedValue).where(
                ConfirmedValue.workspace_id == ctx.workspace_id,
                ConfirmedValue.case_id == case.case_id,
                ConfirmedValue.field_key.in_(keys),
            )
        ).scalars()
    }
    return all(statuses.get(key) in CONFIRMED_STATUSES for key in keys)


def blocking_reasons(
    session: Session,
    ctx: WorkspaceContext,
    approval: ApprovalRequest,
    draft: Draft,
    case: Case,
    contact: BuyerContact | None,
    inp: ApproveInput,
) -> list[str]:
    """Every reason approval cannot go ahead now, in a fixed order (empty when it can)."""
    if contact is None:
        return ["contact_not_saved"]
    reasons: list[str] = []
    if message_hash(session, draft, contact) != inp.content_hash:
        reasons.append("content_changed")
    if not inp.case_content_version == approval.case_content_version == case.content_version:
        reasons.append("content_version_changed")
    run = latest_run(session, ctx, case.case_id)
    if run is None or is_stale(run, case):
        reasons.append("checks_stale")
    if not _cited_values_confirmed(session, ctx, draft, case):
        reasons.append("cited_value_unconfirmed")
    if contact_needs_address_check(session, contact) and not inp.address_checked:
        reasons.append("contact_new_or_changed_unchecked")
    return reasons


def _replay_or_refuse(
    session: Session,
    ctx: WorkspaceContext,
    approval: ApprovalRequest,
    inp: ApproveInput,
    digest: str,
) -> Claim:
    """An approval that is no longer 'requested': the same key and body replays, anything else is refused."""
    if approval.status != "approved":
        raise approval_blocked(["approval_voided"])
    if approval.idempotency_key != inp.idempotency_key or approval.approve_body_digest != digest:
        raise approval_blocked(["approval_already_used"])
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id)
    case = case_service.get_case(session, ctx, draft.case_id)
    contact = scoped(session, ctx, BuyerContact, "contact_id").require(
        approval.selected_contact_id or ""
    )
    return Claim(approval, case, draft, contact, replay=True)


def claim_approval(
    session: Session, ctx: WorkspaceContext, inp: ApproveInput, *, now: Clock = utc_now
) -> Claim:
    """Transaction T1. Raises AppError (forbidden, validation_failed, not_found, approval_blocked)."""
    if not ctx.is_owner:
        raise forbidden()
    if not inp.idempotency_key:
        raise validation_failed("Idempotency-Key", "The Idempotency-Key header is required.")
    approval = scoped(session, ctx, ApprovalRequest, "approval_id").require(
        inp.approval_id, what="The approval"
    )
    digest = body_digest(inp.body())
    if approval.status != "requested":
        return _replay_or_refuse(session, ctx, approval, inp, digest)
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id, what="The draft")
    case = case_service.get_case(session, ctx, draft.case_id)
    contact = _saved_contact(session, ctx, inp.selected_contact_id, case)
    reasons = blocking_reasons(session, ctx, approval, draft, case, contact, inp)
    if reasons or contact is None:
        raise approval_blocked(reasons)

    claimed = session.execute(
        update(ApprovalRequest)
        .where(
            ApprovalRequest.approval_id == approval.approval_id,
            ApprovalRequest.status == "requested",
        )
        .values(
            status="approved",
            decided_by=ctx.user_id,
            decided_at=now(),
            content_hash=inp.content_hash,
            selected_contact_id=contact.contact_id,
            address_checked=inp.address_checked,
            idempotency_key=inp.idempotency_key,
            approve_body_digest=digest,
        )
        .execution_options(synchronize_session=False)
    )
    if (
        rows_changed(claimed) == 0
    ):  # another caller won the compare-and-set between our read and our write
        session.refresh(approval)
        return _replay_or_refuse(session, ctx, approval, inp, digest)

    session.refresh(approval)
    draft.status = "approved"
    case_service.set_send_marker(
        session, ctx, case.case_id, approval.approval_id, approval.case_content_version, now=now
    )
    case_service.add_timeline(
        session, ctx, case, "approved", f"Approval {approval.approval_id} approved", now=now
    )
    record(
        session,
        ctx,
        "approval-approved",
        case_id=case.case_id,
        ref=("approval", approval.approval_id),
        now=now,
    )
    return Claim(approval, case, draft, contact, replay=False)


cited_values_confirmed = _cited_values_confirmed
