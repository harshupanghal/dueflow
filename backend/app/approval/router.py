"""Draft and approval routes (C1)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from app.approval import drafts, review, send_flow
from app.approval.approve import ApproveInput
from app.audit.gate import authorize
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.deps import get_mail

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateDraftBody(StrictModel):
    exceptionIds: list[str] = Field(max_length=20)  # noqa: N815 - contract field names
    proposedContactId: str | None = Field(default=None, max_length=36)  # noqa: N815


class EditDraftBody(StrictModel):
    subject: str = Field(max_length=400)
    body: str = Field(max_length=20000)
    proposedContactId: str | None = Field(default=None, max_length=36)  # noqa: N815
    draftVersion: int = Field(ge=0, le=1_000_000)  # noqa: N815
    attachmentDocumentIds: list[Annotated[str, Field(max_length=36)]] | None = Field(  # noqa: N815
        default=None, max_length=20
    )


class ApproveBody(StrictModel):
    selectedContactId: str = Field(max_length=36)  # noqa: N815
    contentHash: str = Field(max_length=64)  # noqa: N815
    caseContentVersion: int = Field(ge=0, le=1_000_000)  # noqa: N815
    addressChecked: bool = False  # noqa: N815


class RejectBody(StrictModel):
    reason: str = Field(max_length=1000)


@router.get("/cases/{case_id}/drafts", name="list_drafts")
def list_drafts(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": drafts.list_drafts(s, auth.ctx, case_id)}


@router.post("/cases/{case_id}/drafts", status_code=201, name="create_draft")
def create_draft(
    case_id: str, body: CreateDraftBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        return drafts.create_draft(
            s, auth.ctx, case_id, body.exceptionIds, body.proposedContactId, now=clock
        )


@router.put("/drafts/{draft_id}", name="edit_draft")
def edit_draft(
    draft_id: str, body: EditDraftBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        return drafts.edit_draft(
            s,
            auth.ctx,
            draft_id,
            body.subject,
            body.body,
            body.proposedContactId,
            body.draftVersion,
            attachment_ids=body.attachmentDocumentIds,
            now=clock,
        )


@router.post("/drafts/{draft_id}/approval-requests", status_code=201, name="request_approval")
def request_approval(draft_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return drafts.request_approval(s, auth.ctx, draft_id, now=clock)


@router.get("/approvals", name="list_approvals")
def list_approvals(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "approve-send", now=clock)
    with db.begin() as s:
        return {"items": review.list_open_approvals(s, auth.ctx)}


@router.get("/approvals/{approval_id}", name="get_approval")
def get_approval(
    approval_id: str,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    contactId: str | None = Query(default=None, max_length=36),  # noqa: N803 - contract query name
) -> dict[str, Any]:
    authorize(db, auth.ctx, "approve-send", now=clock)
    with db.begin() as s:
        return review.preview(s, auth.ctx, approval_id, contactId)


@router.post("/approvals/{approval_id}/approve", status_code=202, name="approve")
def approve(
    approval_id: str,
    body: ApproveBody,
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=100)] = None,
) -> dict[str, Any]:
    inp = ApproveInput(
        approval_id=approval_id,
        idempotency_key=(idempotency_key or "").strip(),
        selected_contact_id=body.selectedContactId,
        content_hash=body.contentHash,
        case_content_version=body.caseContentVersion,
        address_checked=body.addressChecked,
    )
    return send_flow.approve_and_send(
        db, get_mail(request), request.app.state.read_original, auth.ctx, inp, now=clock
    )


@router.post("/approvals/{approval_id}/reject", name="reject")
def reject(
    approval_id: str, body: RejectBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "reject-send", now=clock)
    with db.begin() as s:
        return review.reject(s, auth.ctx, approval_id, body.reason, now=clock)
