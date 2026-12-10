"""How a draft and an approval are shown (C1). Reads only."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.case import service as case_service
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import ApprovalRequest, Buyer, Case, Draft, SendAttempt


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


def release_draft(session: Session, ctx: WorkspaceContext, approval_id: str) -> None:
    """A message that was not sent goes back to an editable draft; the approval stays spent."""
    approval = scoped(session, ctx, ApprovalRequest, "approval_id").require(approval_id)
    draft = scoped(session, ctx, Draft, "draft_id").require(approval.draft_id)
    draft.status = "draft"
