"""Drafts: create, list, edit and request approval (BR7.1 to BR7.3). Owner review is in ``review.py``.

The draft text is assembled by fixed code from the cited statements of the chosen exceptions: no
model writes the message in U1. The Owner approves one exact message for one recipient; sending is
``delivery.send_once`` and happens only after the claim transaction committed.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.approval import attachments
from app.approval.message import body, subject
from app.approval.views import approval_view, draft_view
from app.audit.recorder import record
from app.case import service as case_service
from app.exceptions.service import exceptions_view, latest_run, require_exceptions
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, validation_failed, version_conflict
from app.platform.models import ApprovalRequest, BuyerContact, Case, Draft
from app.rules.check_run import is_stale

EDITABLE = ("draft", "approval-requested", "rejected", "voided")
REQUESTABLE_DRAFT = ("draft", "rejected", "voided")


def saved_contact(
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
    if any(e.status == "resolved" for e in chosen):
        raise validation_failed(
            "exceptionIds", "A resolved exception is not chased again. Reopen it first."
        )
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
        saved_contact(session, ctx, case, proposed_contact_id)
    moment = now()
    rules = {v["ruleId"] for v in views.values() if v["statements"]}
    draft = Draft(
        draft_id=new_id(), workspace_id=ctx.workspace_id, case_id=case_id, exception_ids=list(exception_ids),
        subject=subject(case.po_reference, rules),
        body=body([s["text"] for s in statements], rules),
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
    attachment_ids: list[str] | None = None,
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
        saved_contact(session, ctx, case, proposed_contact_id)
    if attachment_ids is not None:  # left out by a caller that does not change them
        attachment_ids = attachments.chosen(session, ctx, case.case_id, attachment_ids)
    _void_open_approval(session, ctx, case, draft, now)
    if attachment_ids is not None:
        draft.attachment_document_ids = attachment_ids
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
