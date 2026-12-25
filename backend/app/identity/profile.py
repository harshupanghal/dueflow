"""What a person can change about themselves: their name and password, in all their workspaces."""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select, update

from app.audit.recorder import record
from app.identity import accounts
from app.identity import security as sec
from app.identity.service import AuthContext, me
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import conflict, validation_failed
from app.platform.models import AppUser, Session
from app.platform.reset_models import PasswordResetToken

NAME_MAX = 80
WRONG_PASSWORDS, FIFTEEN_MINUTES = 5, 15 * 60


def set_name(db: Database, auth: AuthContext, name: str, *, now: Clock = utc_now) -> dict[str, Any]:
    """An empty name takes it back; the address is shown again."""
    name = " ".join(name.split())
    if len(name) > NAME_MAX:
        raise validation_failed("name", f"Use up to {NAME_MAX} characters.")
    with db.begin() as session:
        accounts.lock(session, auth.email)
        accounts.set_display_name(session, auth.email, name or None)
    return me(db, auth, now=now)


def change_password(
    db: Database, auth: AuthContext, current: str, new: str, *, now: Clock = utc_now
) -> None:
    """This session goes on; every other one of the address ends, and mailed reset links too."""
    if not sec.PASSWORD_MIN <= len(new) <= sec.PASSWORD_MAX:
        raise validation_failed(
            "newPassword", f"Use {sec.PASSWORD_MIN} to {sec.PASSWORD_MAX} characters."
        )
    key = f"password:account:{sec.sha256_hex(auth.email)}"
    if rate_limit.is_blocked(db, key, WRONG_PASSWORDS, FIFTEEN_MINUTES, now):
        raise rate_limit.limited(FIFTEEN_MINUTES)
    with db.begin() as session:
        user = session.get(AppUser, auth.ctx.user_id)
        assert user is not None
        if "password" not in user.sign_in_methods:
            raise conflict("no_password", "You sign in with Google and have no password yet.")
        stored = user.password_hash
    if not sec.verify_password(stored, current):
        rate_limit.hit(db, key, FIFTEEN_MINUTES, now)
        raise validation_failed("currentPassword", "Your current password is not correct.")
    password_hash = sec.hash_password(new)
    with db.begin() as session:
        accounts.lock(session, auth.email)
        accounts.set_password(session, auth.email, password_hash)
        mine = select(AppUser.user_id).where(AppUser.email == auth.email)
        session.execute(
            delete(Session).where(
                Session.user_id.in_(mine), Session.session_id != sec.sha256_hex(auth.raw_session)
            )
        )
        session.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id.in_(mine), PasswordResetToken.used_at.is_(None))
            .values(used_at=now())
        )
        for member in accounts.memberships(session, auth.email, "active"):
            ctx = WorkspaceContext(
                member.workspace_id, member.user_id, member.role, auth.ctx.request_id
            )
            record(session, ctx, "sign-in-changed", ref=("user", member.user_id), now=now)
