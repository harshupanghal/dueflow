"""Drafts, approval requests, preview, reject and the approve-and-send flow (BR7.1 to BR7.8, FR10.3).

The draft text is assembled by fixed code from the cited statements of the chosen exceptions: no
model writes the message in U1. The Owner approves one exact message for one recipient; sending is
``delivery.send_once`` and happens only after the claim transaction committed.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.approval import approve as approve_module
from app.approval.approve import (
    ApproveInput,
    claim_approval,
    contact_needs_address_check,
    message_hash,
)
from app.audit.recorder import record
from app.case import service as case_service
from app.delivery.mail import MailProvider
from app.delivery.send_once import MessageSnapshot, SendRefused, send
from app.exceptions.service import exceptions_view, latest_run, require_exceptions
from app.platform.authz import authorize
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import (
    AppError,
    approval_blocked,
    conflict,
    validation_failed,
    version_conflict,
)
from app.platform.logging import log_error
from app.platform.models import (
    ApprovalRequest,
    Buyer,
    BuyerContact,
    Case,
    Document,
    Draft,
    SendAttempt,
)
from app.rules.check_run import is_stale

EDITABLE = ("draft", "approval-requested", "rejected", "voided")
REQUESTABLE_DRAFT = ("draft", "rejected", "voided")


def draft_view(draft: Draft) -> dict[str, Any]:
    view: dict[str, Any] = {
        "draftId": draft.draft_id,
        "subject": draft.subject,
        "body": draft.body,
        "citations": draft.citations,
        "attachmentDocumentIds": draft.attachment_document_ids,
        "draftVersion": draft.version,
        "status": draft.status,
    }
    if draft.proposed_contact_id is not None:  # not nullable in C1: absent when there is none
        view["proposedContactId"] = draft.proposed_contact_id
    return view


def _saved_contact(
    session: Session, ctx: WorkspaceContext, case: Case, contact_id: str
) -> BuyerContact:
    contact = scoped(session, ctx, BuyerContact, "contact_id").get(contact_id)
    if contact is None or contact.buyer_id != case.buyer_id:
        raise conflict("contact_not_saved", "That contact is not saved for this buyer.")
    return contact


def create_draft(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    exception_ids: list[str],
    proposed_contact_id: str | None,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    if not exception_ids:
        raise validation_failed("exceptionIds", "Choose at least one exception.")
    if case.state != "checks-complete":
        raise conflict("checks_not_complete", "Run the checks before drafting a message.")
    run = latest_run(session, ctx, case_id)
    if run is None or is_stale(run, case):
        raise conflict("checks_stale", "The checks are out of date. Run them again.")
    chosen = require_exceptions(session, ctx, case_id, exception_ids)
    if len(chosen) != len(set(exception_ids)):
        raise validation_failed("exceptionIds", "An exception does not belong to this case.")
    views = {
        v["exceptionId"]: v
        for v in exceptions_view(session, ctx, case)
        if v["exceptionId"] in set(exception_ids)
    }
    statements = [s for v in views.values() for s in v["statements"]]
    if not statements:
        raise conflict(
            "no_cited_statement", "None of the chosen exceptions has a statement with a source."
        )
    citations: list[dict[str, Any]] = []
    for statement in statements:
        for source in statement["sources"]:
            if source not in citations:
                citations.append(source)
    if proposed_contact_id is not None:
        _saved_contact(session, ctx, case, proposed_contact_id)
    moment = now()
    draft = Draft(
        draft_id=new_id(), workspace_id=ctx.workspace_id, case_id=case_id, exception_ids=list(exception_ids),
        subject=f"Query on {case.po_reference}: quantity differs"[:200],
        body=("\n".join(s["text"] for s in statements) + "\nPlease confirm the correct quantity.")[:10000],
        citations=citations, attachment_document_ids=[], proposed_contact_id=proposed_contact_id,
        status="draft", version=1, created_by=ctx.user_id or "", created_at=moment, updated_at=moment,
    )  # fmt: skip
    session.add(draft)
    session.flush()
    case_service.add_timeline(session, ctx, case, "draft", "Draft created", now=now)
    record(session, ctx, "draft-created", case_id=case_id, ref=("draft", draft.draft_id), now=now)
    return draft_view(draft)


def list_drafts(session: Session, ctx: WorkspaceContext, case_id: str) -> list[dict[str, Any]]:
    case_service.get_case(session, ctx, case_id)
    rows = scoped(session, ctx, Draft, "draft_id").list(
        Draft.case_id == case_id, order_by=(Draft.created_at, Draft.draft_id)
    )
    return [draft_view(d) for d in rows]


def _open_approval(session: Session, draft_id: str) -> ApprovalRequest | None:
    return session.execute(
        select(ApprovalRequest)
        .where(ApprovalRequest.draft_id == draft_id, ApprovalRequest.status == "requested")
        .with_for_update()
    ).scalar_one_or_none()


def _void_open_approval(
    session: Session, ctx: WorkspaceContext, case: Case, draft: Draft, now: Clock
) -> None:
    approval = _open_approval(session, draft.draft_id)
    if approval is None:
        return
    approval.status, approval.reason, approval.decided_at = "voided", "The draft was edited.", now()
    record(
        session,
        ctx,
        "approval-voided",
        case_id=case.case_id,
        ref=("approval", approval.approval_id),
        now=now,
    )
    if case.state == "awaiting-approval" and case.send_marker == "none":
        case_service.request_transition(
            session, ctx, case.case_id, "void-approval", case.version, now=now
        )


def edit_draft(
    session: Session,
    ctx: WorkspaceContext,
    draft_id: str,
    subject: str,
    body: str,
    proposed_contact_id: str | None,
    draft_version: int,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    draft = scoped(session, ctx, Draft, "draft_id").require(
        draft_id, for_update=True, what="The draft"
    )
    case = case_service.get_case(session, ctx, draft.case_id, for_update=True)
    if draft.status not in EDITABLE:
        raise conflict("draft_not_editable", "This draft was already approved.")
    if draft.version != draft_version:
        raise version_conflict(draft.version, draft_view(draft))
    subject, body = subject.strip(), body.strip()
    if not 1 <= len(subject) <= 200:
        raise validation_failed("subject", "Enter 1 to 200 characters.")
    if not 1 <= len(body) <= 10000:
        raise validation_failed("body", "Enter 1 to 10000 characters.")
    if proposed_contact_id is not None:
        _saved_contact(session, ctx, case, proposed_contact_id)
    _void_open_approval(session, ctx, case, draft, now)
    draft.subject, draft.body, draft.proposed_contact_id = subject, body, proposed_contact_id
    draft.status, draft.version, draft.updated_at = "draft", draft.version + 1, now()
    record(
        session, ctx, "draft-edited", case_id=case.case_id, ref=("draft", draft.draft_id), now=now
    )
    return draft_view(draft)


def request_approval(
    session: Session, ctx: WorkspaceContext, draft_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    draft = scoped(session, ctx, Draft, "draft_id").require(
        draft_id, for_update=True, what="The draft"
    )
    case = case_service.get_case(session, ctx, draft.case_id, for_update=True)
    if draft.status not in REQUESTABLE_DRAFT:
        raise conflict("draft_not_requestable", "This draft already has a request or was approved.")
    run = latest_run(session, ctx, case.case_id)
    if case.state != "checks-complete" or run is None or is_stale(run, case):
        raise conflict("checks_stale", "The checks are out of date. Run them again.")
    approval = ApprovalRequest(
        approval_id=new_id(), workspace_id=ctx.workspace_id, draft_id=draft.draft_id,
        case_content_version=case.content_version, status="requested", requested_by=ctx.user_id or "",
        requested_at=now(),
    )  # fmt: skip
    session.add(approval)
    session.flush()
    draft.status = "approval-requested"
    case_service.request_transition(
        session, ctx, case.case_id, "request-approval", case.version, now=now
    )
    case_service.add_timeline(
        session, ctx, case, "approval-requested", "Approval requested", now=now
    )
    record(
        session,
        ctx,
        "approval-requested",
        case_id=case.case_id,
        ref=("approval", approval.approval_id),
        now=now,
    )
    return approval_view(session, ctx, approval)


def _send_result(session: Session, approval: ApprovalRequest, case: Case) -> tuple[str, str | None]:
    attempt = session.execute(
        select(SendAttempt).where(SendAttempt.approval_id == approval.approval_id)
    ).scalar_one_or_none()
    if attempt is not None:
        return attempt.status, attempt.failure_reason
    if (
        approval.status == "approved"
        and case.send_marker == "pending"
        and case.send_marker_approval_id == approval.approval_id
    ):
        return "pending", None
    return "none", None


def approval_view(
    session: Session,
    ctx: WorkspaceContext,
    approval: ApprovalRequest,
    warnings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id)
    case = case_service.get_case(session, ctx, draft.case_id)
    buyer = scoped(session, ctx, Buyer, "buyer_id").require(case.buyer_id)
    result, reason = _send_result(session, approval, case)
    return {
        "approvalId": approval.approval_id,
        "caseId": case.case_id,
        "caseNumber": case.case_number,
        "buyerName": buyer.name,
        "requestedBy": approval.requested_by,
        "requestedAt": approval.requested_at.isoformat(),
        "status": approval.status,
        "warnings": warnings or [],
        "sendResult": result,
        "failureReason": reason,
    }


def list_open_approvals(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    rows = scoped(session, ctx, ApprovalRequest, "approval_id").list(
        ApprovalRequest.status == "requested",
        order_by=(ApprovalRequest.requested_at, ApprovalRequest.approval_id),
    )
    return [approval_view(session, ctx, a) for a in rows]


def _default_contact(
    session: Session, ctx: WorkspaceContext, case: Case, draft: Draft
) -> BuyerContact | None:
    if draft.proposed_contact_id:
        return scoped(session, ctx, BuyerContact, "contact_id").get(draft.proposed_contact_id)
    contacts = scoped(session, ctx, BuyerContact, "contact_id").list(
        BuyerContact.buyer_id == case.buyer_id
    )
    return contacts[0] if len(contacts) == 1 else None


def preview(
    session: Session, ctx: WorkspaceContext, approval_id: str, contact_id: str | None
) -> dict[str, Any]:
    approval = scoped(session, ctx, ApprovalRequest, "approval_id").require(
        approval_id, what="The approval"
    )
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id)
    case = case_service.get_case(session, ctx, draft.case_id)
    if contact_id is not None:
        try:
            contact: BuyerContact | None = _saved_contact(session, ctx, case, contact_id)
        except AppError:
            raise approval_blocked(["contact_not_saved"]) from None
    else:
        contact = _default_contact(session, ctx, case, draft)
    warnings: list[dict[str, Any]] = []
    run = latest_run(session, ctx, case.case_id)
    if run is None or is_stale(run, case):
        warnings.append({"code": "checks_stale", "effect": "blocks"})
    if not approve_module.cited_values_confirmed(session, ctx, draft, case):
        warnings.append({"code": "cited_value_unconfirmed", "effect": "blocks"})
    if approval.case_content_version != case.content_version:
        warnings.append({"code": "content_changed", "effect": "withdraws"})
    if contact is not None and contact_needs_address_check(session, contact):
        warnings.append(
            {"code": "contact_new_or_changed", "effect": "informs", "requiresAddressCheck": True}
        )
    candidates = scoped(session, ctx, BuyerContact, "contact_id").list(
        BuyerContact.buyer_id == case.buyer_id,
        order_by=(BuyerContact.added_at, BuyerContact.contact_id),
    )
    view = approval_view(session, ctx, approval, warnings)
    view.update(
        subject=draft.subject,
        body=draft.body,
        attachments=[],
        citations=draft.citations,
        contentHash=message_hash(session, draft, contact) if contact is not None else "",
        caseContentVersion=approval.case_content_version,
        selectedContactId=contact.contact_id if contact is not None else None,
        candidateContacts=[
            {
                "contactId": c.contact_id,
                "name": c.name,
                "email": c.email,
                "addedAt": c.added_at.isoformat(),
                **({"changedAt": c.changed_at.isoformat()} if c.changed_at else {}),
                "isNewOrChanged": contact_needs_address_check(session, c),
            }
            for c in candidates
        ],
    )
    return view


def reject(
    session: Session, ctx: WorkspaceContext, approval_id: str, reason: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    reason = reason.strip()
    if not 1 <= len(reason) <= 500:
        raise validation_failed("reason", "Enter a reason of 1 to 500 characters.")
    approval = scoped(session, ctx, ApprovalRequest, "approval_id").require(
        approval_id, for_update=True, what="The approval"
    )
    if approval.status != "requested":
        raise approval_blocked(
            [
                "approval_voided"
                if approval.status in ("voided", "rejected")
                else "approval_already_used"
            ]
        )
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id, for_update=True)
    case = case_service.get_case(session, ctx, draft.case_id, for_update=True)
    approval.status, approval.reason = "rejected", reason
    approval.decided_by, approval.decided_at = ctx.user_id, now()
    draft.status = "rejected"
    case_service.request_transition(
        session, ctx, case.case_id, "reject-approval", case.version, now=now
    )
    case_service.add_timeline(session, ctx, case, "rejected", "Approval rejected", now=now)
    record(
        session,
        ctx,
        "approval-rejected",
        case_id=case.case_id,
        ref=("approval", approval.approval_id),
        now=now,
    )
    return approval_view(session, ctx, approval)


_OUTCOME = {"sent": "sent", "failed": "failed", "unknown": "unknown"}


def attachment_snapshot(
    session: Session, ctx: WorkspaceContext, draft: Draft
) -> list[dict[str, str]]:
    """The draft's attachments with their content hashes, as the claim hashed them (R-04, BR7.4).

    Fails closed: an id that is not a document of this workspace and case refuses the approval, so a
    message is never sent without an attachment the Owner approved.
    """
    ids = list(dict.fromkeys(draft.attachment_document_ids))
    if not ids:
        return []
    found = {
        d.document_id: d
        for d in scoped(session, ctx, Document, "document_id").list(
            Document.document_id.in_(ids), Document.case_id == draft.case_id
        )
    }
    if any(i not in found for i in ids):
        raise approval_blocked(["content_changed"])
    return [{"documentId": i, "contentHash": found[i].content_hash} for i in ids]


def approve_and_send(
    db: Database,
    mail: MailProvider,
    ctx: WorkspaceContext,
    inp: ApproveInput,
    *,
    now: Clock = utc_now,
    send_timeout: float | None = None,
) -> dict[str, Any]:
    """T1 claim, then the send, then the outcome. A repeat of the same request returns the first result."""
    authorize(db, ctx, "approve-send", now=now)
    with db.begin() as session:
        claim = claim_approval(session, ctx, inp, now=now)
        case_id, draft_id = claim.case.case_id, claim.draft.draft_id
        snapshot = MessageSnapshot(
            subject=claim.draft.subject,
            body=claim.draft.body,
            attachments=attachment_snapshot(session, ctx, claim.draft),
            citations=list(claim.draft.citations),
            recipient_contact_id=claim.contact.contact_id,
        )
        replay = claim.replay
    if not replay:
        kwargs: dict[str, Any] = {} if send_timeout is None else {"timeout_seconds": send_timeout}
        try:
            result = send(
                db, mail, ctx, case_id=case_id, approval_id=inp.approval_id, approver_user_id=ctx.user_id or "",
                content_hash=inp.content_hash, snapshot=snapshot, now=now, **kwargs,
            )  # fmt: skip
        except SendRefused as exc:
            raise approval_blocked(
                ["content_changed" if exc.reason == "hash_mismatch" else "approval_already_used"]
            ) from None
        try:
            with db.begin() as session:
                case_service.record_send_outcome(
                    session, ctx, case_id, inp.approval_id, _OUTCOME[result.status], now=now
                )
                if result.status == "failed":
                    draft = session.get(Draft, draft_id)
                    assert draft is not None
                    draft.status = "draft"
        except (SQLAlchemyError, AppError):
            log_error(
                "send_outcome_not_recorded", case_id=case_id, error_kind="outcome_write_failed"
            )
    with db.begin() as session:
        approval = scoped(session, ctx, ApprovalRequest, "approval_id").require(inp.approval_id)
        return approval_view(session, ctx, approval)
