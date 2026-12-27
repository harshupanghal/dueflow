"""Forgotten password: an emailed link that works once, for one hour (FR1, NFR2.4, NFR2.6)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, select, update

from app.audit.recorder import record
from app.delivery.mail import Later, MailError, MailProvider, failure_fields, run_now
from app.identity import accounts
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


def _send(mail: MailProvider, email: str, link: str) -> None:
    try:
        mail.send_system_mail(to=email, template="reset", variables={"link": link})
        log_event("reset_mail_sent")
    except MailError as exc:  # the answer must not differ, so the failure is only logged
        log_error("reset_mail_failed", **failure_fields(exc))


def request_reset(
    db: Database,
    mail: MailProvider,
    *,
    app_origin: str,
    email: str,
    source: str,
    request_id: str,
    now: Clock = utc_now,
    later: Later = run_now,
) -> None:
    """Answers the same for every address; only an active account is sent a link."""
    email = sec.normalise_email(email)
    rate_limit.enforce(db, f"reset:source:{source}", SOURCE_LIMIT, HOUR, now)
    rate_limit.enforce(db, f"reset:account:{sec.sha256_hex(email)}", ADDRESS_LIMIT, HOUR, now)
    token = sec.new_token()
    with db.begin() as session:
        active = accounts.memberships(session, email, "active")
        if not active:
            return
        user = active[0]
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
    later(_send, mail, email, f"{app_origin}/reset?token={token}")


def confirm_reset(
    db: Database, token: str, new_password: str, *, request_id: str, now: Clock = utc_now
) -> None:
    """Set the password, spend every reset link and end every session of the address, in all its
    workspaces."""
    if not sec.PASSWORD_MIN <= len(new_password) <= sec.PASSWORD_MAX:
        raise validation_failed(
            "newPassword", f"Use {sec.PASSWORD_MIN} to {sec.PASSWORD_MAX} characters."
        )
    refusal = validation_failed("token", "This link is not valid or has expired.")
    with db.begin() as session:  # nobody without a link makes the server do the slow part
        known = PasswordResetToken.token_hash == sec.sha256_hex(token)
        if session.execute(select(PasswordResetToken.token_id).where(known)).first() is None:
            raise refusal
    password_hash = sec.hash_password(new_password)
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
        assert user is not None
        accounts.lock(session, user.email)
        active = accounts.memberships(session, user.email, "active")
        if not active:
            raise refusal
        accounts.set_password(session, user.email, password_hash)
        mine = select(AppUser.user_id).where(AppUser.email == user.email)
        session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id.in_(mine))
            .values(used_at=moment)
        )
        session.execute(delete(Session).where(Session.user_id.in_(mine)))
        for member in active:
            if "password" not in member.sign_in_methods:  # until now only Google
                member.sign_in_methods = [*member.sign_in_methods, "password"]
        for member in active:  # each workspace's log says that the password changed
            ctx = WorkspaceContext(member.workspace_id, member.user_id, member.role, request_id)
            record(session, ctx, "reset-completed", ref=("user", member.user_id), now=now)
