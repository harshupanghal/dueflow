"""Buyer replies on a case (FR10.7): save, read and record the classification.

A proposed classification is only a suggestion; the timeline changes when a person confirms one.
The timeline records who did it; the audit action list (BR10.4) has no reply actions.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.case import service as case_service
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import not_found, validation_failed
from app.platform.reply_models import REPLY_CLASSES, Reply

MAX_LENGTH = 5000


def reply_view(reply: Reply) -> dict[str, Any]:
    return {
        "replyId": reply.reply_id,
        "text": reply.text,
        "classification": reply.classification,
        "classificationStatus": reply.status,
        "receivedAt": reply.received_at.isoformat(),
    }


def save_reply(
    session: Session, ctx: WorkspaceContext, case_id: str, text: str, *, now: Clock = utc_now
) -> Reply:
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    text = text.strip()
    if not 1 <= len(text) <= MAX_LENGTH:
        raise validation_failed("text", f"Enter 1 to {MAX_LENGTH} characters.")
    reply = Reply(
        reply_id=new_id(), workspace_id=ctx.workspace_id, case_id=case_id, text=text,
        classification=None, status="none", received_at=now(),
    )  # fmt: skip
    session.add(reply)
    session.flush()
    case_service.add_timeline(session, ctx, case, "reply", "Buyer reply added", now=now)
    return reply


def list_replies(session: Session, ctx: WorkspaceContext, case_id: str) -> list[Reply]:
    case_service.get_case(session, ctx, case_id)
    return scoped(session, ctx, Reply, "reply_id").list(
        Reply.case_id == case_id, order_by=(Reply.received_at, Reply.reply_id)
    )


def get_reply(session: Session, ctx: WorkspaceContext, case_id: str, reply_id: str) -> Reply:
    reply = scoped(session, ctx, Reply, "reply_id").require(reply_id, what="The reply")
    if reply.case_id != case_id:
        raise not_found("The reply")
    return reply


def propose(reply: Reply, classification: str | None) -> None:
    """The AI's answer: a suggestion, or ``None`` when it could not give one."""
    if reply.status != "confirmed":  # a person's choice is never overwritten
        reply.classification = classification
        reply.status = "proposed" if classification else "unavailable"


def confirm(
    session: Session,
    ctx: WorkspaceContext,
    reply_id: str,
    classification: str,
    *,
    now: Clock = utc_now,
) -> Reply:
    reply = scoped(session, ctx, Reply, "reply_id").require(
        reply_id, for_update=True, what="The reply"
    )
    if classification not in REPLY_CLASSES:
        raise validation_failed("classification", "Choose one of the listed types.")
    reply.classification, reply.status = classification, "confirmed"
    case = case_service.get_case(session, ctx, reply.case_id, for_update=True)
    case_service.add_timeline(
        session, ctx, case, "classification", f"Buyer reply confirmed as {classification}", now=now
    )
    return reply
