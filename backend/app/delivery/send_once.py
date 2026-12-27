"""EmailDelivery send, at most once per approval (BR8.1 to BR8.5, NFR10.1 to NFR10.6, C6).

Order: recheck the snapshot (hash, saved recipient, Owner approver), write a ``pending`` attempt
(unique per approval) with its audit entry and commit, call the provider outside any transaction with
a timeout, then record sent, failed or unknown in a second transaction. A failed or unknown send is
never retried: a second call for the same approval is refused with ``attempt_exists``.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.approval.binding import content_hash as compute_hash
from app.audit.recorder import record
from app.case import service as case_service
from app.delivery.mail import MailError, MailProvider, failure_fields
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.logging import log_error
from app.platform.models import AppUser, BuyerContact, SendAttempt

SEND_TIMEOUT_SECONDS = 30.0


class SendRefused(Exception):
    """A typed refusal made before any attempt was written: hash_mismatch, approver_not_owner,
    recipient_not_saved or attempt_exists."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class MessageSnapshot:
    subject: str
    body: str
    attachments: list[
        dict[str, Any]
    ]  # documentId, name, mimeType, contentHash and data (the bytes)
    citations: list[dict[str, Any]]
    recipient_contact_id: str


@dataclass(frozen=True)
class SendResult:
    send_attempt_id: str
    status: str  # sent | failed | unknown
    failure_reason: str | None
    provider_message_id: str | None


def _check_snapshot(
    db: Database,
    ctx: WorkspaceContext,
    case_id: str,
    approver_user_id: str,
    expected_hash: str,
    snapshot: MessageSnapshot,
) -> str:
    """Return the recipient address, or raise ``SendRefused``."""
    with db.begin() as session:
        case = case_service.get_case(session, ctx, case_id)
        contact = scoped(session, ctx, BuyerContact, "contact_id").get(
            snapshot.recipient_contact_id
        )
        if contact is None or contact.buyer_id != case.buyer_id:
            raise SendRefused("recipient_not_saved")
        recomputed = compute_hash(
            subject=snapshot.subject,
            body=snapshot.body,
            attachment_hashes=[a["contentHash"] for a in snapshot.attachments],
            citations=snapshot.citations,
            recipient=contact.email,
        )
        if recomputed != expected_hash:
            raise SendRefused("hash_mismatch")
        approver = session.get(AppUser, approver_user_id)
        if (
            approver is None
            or approver.role != "owner"
            or approver.workspace_id != ctx.workspace_id
        ):
            raise SendRefused("approver_not_owner")
        return contact.email


def _write_pending(
    db: Database, ctx: WorkspaceContext, case_id: str, approval_id: str, recipient: str, now: Clock
) -> str:
    attempt_id = new_id()
    try:
        with db.begin() as session:
            session.add(
                SendAttempt(
                    send_attempt_id=attempt_id,
                    workspace_id=ctx.workspace_id,
                    case_id=case_id,
                    approval_id=approval_id,
                    recipient_address=recipient,
                    status="pending",
                    attempted_at=now(),
                )
            )
            session.flush()
            record(
                session,
                ctx,
                "send-attempted",
                case_id=case_id,
                ref=("send_attempt", attempt_id),
                now=now,
            )
    except IntegrityError as exc:
        raise SendRefused("attempt_exists") from exc
    return attempt_id


def _call_with_timeout(call: Callable[[], str], timeout_seconds: float) -> str:
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        return executor.submit(call).result(timeout=timeout_seconds)
    finally:
        executor.shutdown(wait=False)  # a hung provider call is abandoned, never repeated


def send(
    db: Database,
    mail: MailProvider,
    ctx: WorkspaceContext,
    *,
    case_id: str,
    approval_id: str,
    approver_user_id: str,
    content_hash: str,
    snapshot: MessageSnapshot,
    now: Clock = utc_now,
    timeout_seconds: float = SEND_TIMEOUT_SECONDS,
) -> SendResult:
    """Send the approved message once. Raises ``SendRefused`` before any attempt exists."""
    recipient = _check_snapshot(db, ctx, case_id, approver_user_id, content_hash, snapshot)
    attempt_id = _write_pending(db, ctx, case_id, approval_id, recipient, now)
    try:
        provider_id: str | None = _call_with_timeout(
            lambda: mail.send_approved_message(
                to=recipient,
                subject=snapshot.subject,
                body=snapshot.body,
                attachments=snapshot.attachments,
                idempotency_key=approval_id,
            ),
            timeout_seconds,
        )
        status, reason = "sent", None
    except MailError as exc:
        provider_id, reason = None, exc.kind
        status = "failed" if exc.kind == "rejected" else "unknown"
        log_error("approved_send_failed", case_id=case_id, **failure_fields(exc))
    except (
        Exception
    ) as exc:  # a timeout or anything unexpected means no answer: unknown, never retried
        provider_id, status, reason = None, "unknown", "no_answer"
        log_error(
            "approved_send_failed",
            case_id=case_id,
            error_kind="unknown",
            mail_reason="no_answer",
            exception_type=type(exc).__name__,
        )
    try:
        with db.begin() as session:
            attempt = session.get(SendAttempt, attempt_id)
            assert attempt is not None
            attempt.status = status
            attempt.provider_message_id = provider_id
            attempt.failure_reason = reason
            record(
                session,
                ctx,
                "send-result",
                case_id=case_id,
                outcome="success" if status == "sent" else "failed",
                ref=("send_attempt", attempt_id),
                now=now,
            )
    except SQLAlchemyError:
        return SendResult(attempt_id, "unknown", "outcome_write_failed", provider_id)
    return SendResult(attempt_id, status, reason, provider_id)
