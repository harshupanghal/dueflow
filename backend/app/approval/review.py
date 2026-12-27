"""The Owner's side: open approvals, the exact-message preview and rejection (FR10.3, BR7.5)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.approval import approve as approve_module
from app.approval import attachments
from app.approval.approve import contact_needs_address_check, message_hash
from app.approval.drafts import saved_contact
from app.approval.views import approval_view
from app.audit.recorder import record
from app.case import service as case_service
from app.exceptions.service import latest_run
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import scoped
from app.platform.errors import AppError, approval_blocked, validation_failed
from app.platform.models import ApprovalRequest, BuyerContact, Case, Draft
from app.rules.check_run import is_stale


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
            contact: BuyerContact | None = saved_contact(session, ctx, case, contact_id)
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
    if approval.case_content_version != case.content_version or attachments.missing(
        session, ctx, draft
    ):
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
        attachments=attachments.view(session, ctx, draft),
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
