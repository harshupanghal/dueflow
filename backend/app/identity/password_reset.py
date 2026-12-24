"""Forgotten password: an emailed link that works once, for one hour (FR1, NFR2.4, NFR2.6)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, select, update

from app.audit.recorder import record
from app.delivery.mail import MailError, MailProvider, failure_fields
from app.identity import security as sec
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.errors import validation_failed
from app.platform.logging import log_error, log_event
from app.platform.models import AppUser, Session
from app.platform.reset_models import PasswordResetToken

RESET_HOURS = 1
HOUR = 60 * 60
ADDRESS_LIMIT, SOURCE_LIMIT = 5, 20


def request_reset(
    db: Database,
    mail: MailProvider,
    *,
    app_origin: str,
    email: str,
    source: str,
    request_id: str,
    now: Clock = utc_now,
) -> None:
    """Answers the same for every address; only an active account is sent a link."""
    email = sec.normalise_email(email)
    rate_limit.enforce(db, f"reset:source:{source}", SOURCE_LIMIT, HOUR, now)
    rate_limit.enforce(db, f"reset:account:{sec.sha256_hex(email)}", ADDRESS_LIMIT, HOUR, now)
    token = sec.new_token()
    with db.begin() as session:
        user = session.execute(select(AppUser).where(AppUser.email == email)).scalar_one_or_none()
        if user is None or user.status != "active":
            return
        moment = now()
        session.add(
            PasswordResetToken(
                token_id=new_id(),
                user_id=user.user_id,
                token_hash=sec.sha256_hex(token),
                expires_at=moment + timedelta(hours=RESET_HOURS),
            )
        )
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        record(session, ctx, "reset-requested", ref=("user", user.user_id), now=now)
    try:
        mail.send_system_mail(
            to=email, template="reset", variables={"link": f"{app_origin}/reset?token={token}"}
        )
        log_event("reset_mail_sent")
    except MailError as exc:  # the answer must not differ, so the failure is only logged
        log_error("reset_mail_failed", **failure_fields(exc))


def confirm_reset(
    db: Database, token: str, new_password: str, *, request_id: str, now: Clock = utc_now
) -> None:
    """Set the password, spend every reset link of the user and end their sessions."""
    if not sec.PASSWORD_MIN <= len(new_password) <= sec.PASSWORD_MAX:
        raise validation_failed(
            "newPassword", f"Use {sec.PASSWORD_MIN} to {sec.PASSWORD_MAX} characters."
        )
    password_hash = sec.hash_password(new_password)
    refusal = validation_failed("token", "This link is not valid or has expired.")
    with db.begin() as session:
        row = session.execute(
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == sec.sha256_hex(token))
            .with_for_update()
        ).scalar_one_or_none()
        moment = now()
        if row is None or row.used_at is not None or row.expires_at <= moment:
            raise refusal
        user = session.get(AppUser, row.user_id)
        if user is None or user.status != "active":
            raise refusal
        user.password_hash = password_hash
        session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user.user_id)
            .values(used_at=moment)
        )
        session.execute(delete(Session).where(Session.user_id == user.user_id))
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        record(session, ctx, "reset-completed", ref=("user", user.user_id), now=now)
