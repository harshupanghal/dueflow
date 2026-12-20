"""Approve and send: claim the approval, send once, record the outcome (BR7.4 to BR8)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.approval.approve import ApproveInput, claim_approval
from app.approval.views import approval_view
from app.case import service as case_service
from app.delivery.mail import MailProvider
from app.delivery.send_once import MessageSnapshot, SendRefused, send
from app.exceptions.service import mark_addressed
from app.platform.authz import authorize
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, approval_blocked
from app.platform.logging import log_error
from app.platform.models import ApprovalRequest, Document, Draft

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
        exception_ids = list(claim.draft.exception_ids)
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
                if result.status == "sent" and exception_ids:
                    mark_addressed(session, ctx, case_id, exception_ids, now=now)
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
