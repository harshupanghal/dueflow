"""Buyer reply routes (C1). They live here because adding a reply also starts classification."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.case import replies
from app.extraction import reply_job
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform import rate_limit

router = APIRouter()
REPLIES_PER_HOUR = 60  # each may be one question to the AI account all workspaces share
HOUR = 60 * 60


class ReplyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=10000)


class ClassificationBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classification: str = Field(max_length=20)


@router.post("/cases/{case_id}/replies", status_code=201, name="add_reply")
def add_reply(
    case_id: str, body: ReplyBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    rate_limit.enforce(
        db, f"reply:workspace:{auth.ctx.workspace_id}", REPLIES_PER_HOUR, HOUR, clock
    )
    with db.begin() as s:
        reply = replies.save_reply(s, auth.ctx, case_id, body.text, now=clock)
        job = reply_job.enqueue_if_on(s, auth.ctx, case_id, now=clock)
        return {"reply": replies.reply_view(reply), "job": job}


@router.get("/cases/{case_id}/replies", name="list_replies")
def list_replies(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        found = replies.list_replies(s, auth.ctx, case_id)
        return {"items": [replies.reply_view(r) for r in found]}


@router.get("/cases/{case_id}/replies/{reply_id}", name="get_reply")
def get_reply(case_id: str, reply_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return replies.reply_view(replies.get_reply(s, auth.ctx, case_id, reply_id))


@router.put("/replies/{reply_id}/classification", name="confirm_classification")
def confirm(
    reply_id: str, body: ClassificationBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        reply = replies.confirm(s, auth.ctx, reply_id, body.classification, now=clock)
        return replies.reply_view(reply)
