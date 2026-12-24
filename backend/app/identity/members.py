"""Workspace members: list, invite, join, change role, remove (FR1.5, FR2.3).

A removed user keeps their row because audit entries and case records refer to it; their sessions end
and they can no longer sign in. A workspace always keeps at least one active Owner.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session as DbSession

from app.audit.recorder import record
from app.delivery.mail import MailError, MailProvider, failure_fields
from app.identity import security as sec
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.errors import AppError, validation_failed
from app.platform.invite_models import Invite
from app.platform.logging import log_error, log_event
from app.platform.models import AppUser, Session, Workspace

INVITE_DAYS = 7
INVITES_PER_HOUR = 20
JOIN_SOURCE_LIMIT = 20
HOUR = 60 * 60


def _invite_view(invite: Invite, now: datetime) -> dict[str, Any]:
    expired = invite.status == "pending" and invite.expires_at <= now
    return {
        "inviteId": invite.invite_id,
        "email": invite.email,
        "role": invite.role,
        "status": "expired" if expired else invite.status,
        "expiresAt": invite.expires_at.isoformat(),
    }


def list_members(db: Database, ctx: WorkspaceContext, *, now: Clock = utc_now) -> dict[str, Any]:
    with db.begin() as session:
        users = session.execute(
            select(AppUser)
            .where(AppUser.workspace_id == ctx.workspace_id, AppUser.status != "removed")
            .order_by(AppUser.created_at, AppUser.user_id)
        ).scalars()
        invites = session.execute(
            select(Invite)
            .where(Invite.workspace_id == ctx.workspace_id, Invite.status == "pending")
            .order_by(Invite.created_at, Invite.invite_id)
        ).scalars()
        return {
            "users": [{"userId": u.user_id, "email": u.email, "role": u.role} for u in users],
            "invites": [_invite_view(i, now()) for i in invites],
        }


def _taken(session: DbSession, workspace_id: str, email: str) -> bool:
    """An account blocks the address unless it was removed from this same workspace."""
    user = session.execute(select(AppUser).where(AppUser.email == email)).scalar_one_or_none()
    return user is not None and not (user.status == "removed" and user.workspace_id == workspace_id)


def _send(mail: MailProvider, email: str, link: str) -> None:
    try:
        mail.send_system_mail(to=email, template="invite", variables={"link": link})
        log_event("invite_mail_sent")
    except MailError as exc:  # the invite stays listed, so the Owner can resend it
        log_error("invite_mail_failed", **failure_fields(exc))


def _limit(db: Database, ctx: WorkspaceContext, now: Clock) -> None:
    rate_limit.enforce(db, f"invite:{ctx.workspace_id}", INVITES_PER_HOUR, HOUR, now)


def invite(
    db: Database,
    mail: MailProvider,
    ctx: WorkspaceContext,
    *,
    app_origin: str,
    email: str,
    role: str,
    now: Clock = utc_now,
) -> dict[str, Any]:
    _limit(db, ctx, now)
    email = sec.normalise_email(email)
    if not sec.is_valid_email(email):
        raise validation_failed("email", "Enter a valid email address.")
    token = sec.new_token()
    with db.begin() as session:
        if _taken(session, ctx.workspace_id, email):
            raise validation_failed("email", "That address already has an account.")
        waiting = session.execute(
            select(Invite.invite_id).where(
                Invite.workspace_id == ctx.workspace_id,
                Invite.email == email,
                Invite.status == "pending",
            )
        ).first()
        if waiting is not None:
            raise validation_failed("email", "That address is already invited. Use Resend.")
        moment = now()
        row = Invite(
            invite_id=new_id(),
            workspace_id=ctx.workspace_id,
            email=email,
            role=role,
            status="pending",
            token_hash=sec.sha256_hex(token),
            expires_at=moment + timedelta(days=INVITE_DAYS),
            invited_by=ctx.user_id,
            created_at=moment,
        )
        session.add(row)
        session.flush()
        record(session, ctx, "user-invited", ref=("invite", row.invite_id), now=now)
        view = _invite_view(row, moment)
    _send(mail, email, f"{app_origin}/join?token={token}")
    return view


def resend(
    db: Database,
    mail: MailProvider,
    ctx: WorkspaceContext,
    invite_id: str,
    *,
    app_origin: str,
    now: Clock = utc_now,
) -> None:
    """A new token and a new expiry; the earlier link stops working."""
    _limit(db, ctx, now)
    token = sec.new_token()
    with db.begin() as session:
        row = session.get(Invite, invite_id, with_for_update=True)
        if row is None or row.workspace_id != ctx.workspace_id or row.status != "pending":
            raise AppError("not_found", "The invitation was not found.")
        row.token_hash = sec.sha256_hex(token)
        row.expires_at = now() + timedelta(days=INVITE_DAYS)
        record(session, ctx, "user-invited", ref=("invite", row.invite_id), now=now)
        email = row.email
    _send(mail, email, f"{app_origin}/join?token={token}")


def accept(
    db: Database,
    *,
    token: str,
    password: str,
    source: str,
    request_id: str,
    now: Clock = utc_now,
) -> dict[str, str]:
    """The emailed token proves the address, so the account is verified at once. Works once."""
    rate_limit.enforce(db, f"join:source:{source}", JOIN_SOURCE_LIMIT, HOUR, now)
    if not sec.PASSWORD_MIN <= len(password) <= sec.PASSWORD_MAX:
        raise validation_failed(
            "password", f"Use {sec.PASSWORD_MIN} to {sec.PASSWORD_MAX} characters."
        )
    password_hash = sec.hash_password(password)
    refusal = validation_failed("token", "This invitation is not valid or has expired.")
    with db.begin() as session:
        row = session.execute(
            select(Invite).where(Invite.token_hash == sec.sha256_hex(token)).with_for_update()
        ).scalar_one_or_none()
        moment = now()
        if row is None or row.status != "pending" or row.expires_at <= moment:
            raise refusal
        if _taken(session, row.workspace_id, row.email):
            raise refusal
        user = session.execute(
            select(AppUser).where(AppUser.email == row.email)
        ).scalar_one_or_none()
        if user is None:
            user = AppUser(
                user_id=new_id(),
                workspace_id=row.workspace_id,
                email=row.email,
                sign_in_methods=["password"],
                created_at=moment,
            )
            session.add(user)
        user.role = row.role
        user.status = "active"
        user.password_hash = password_hash
        user.email_verified_at = moment
        row.status = "accepted"
        session.flush()
        ctx = WorkspaceContext(row.workspace_id, user.user_id, row.role, request_id)
        record(session, ctx, "invite-accepted", ref=("user", user.user_id), now=now)
        return {"email": user.email}


def _member(session: DbSession, ctx: WorkspaceContext, user_id: str) -> AppUser:
    # Locking the workspace row makes two Owners demoting each other take turns.
    session.get(Workspace, ctx.workspace_id, with_for_update=True)
    user = session.get(AppUser, user_id)
    if user is None or user.workspace_id != ctx.workspace_id or user.status == "removed":
        raise AppError("not_found", "The user was not found.")
    return user


def _keep_an_owner(session: DbSession, ctx: WorkspaceContext, leaving: AppUser) -> None:
    others = session.execute(
        select(func.count())
        .select_from(AppUser)
        .where(
            AppUser.workspace_id == ctx.workspace_id,
            AppUser.role == "owner",
            AppUser.status == "active",
            AppUser.user_id != leaving.user_id,
        )
    ).scalar_one()
    if leaving.role == "owner" and others == 0:
        raise AppError(
            "conflict", "The workspace needs at least one Owner.", {"reason": "last_owner"}
        )


def change_role(
    db: Database, ctx: WorkspaceContext, user_id: str, role: str, *, now: Clock = utc_now
) -> None:
    with db.begin() as session:
        user = _member(session, ctx, user_id)
        if user.role == role:
            return
        _keep_an_owner(session, ctx, user)
        user.role = role
        record(session, ctx, "role-changed", ref=("user", user.user_id), now=now)


def remove(db: Database, ctx: WorkspaceContext, user_id: str, *, now: Clock = utc_now) -> None:
    with db.begin() as session:
        user = _member(session, ctx, user_id)
        _keep_an_owner(session, ctx, user)
        user.status = "removed"
        session.execute(delete(Session).where(Session.user_id == user.user_id))
        record(session, ctx, "user-removed", ref=("user", user.user_id), now=now)
