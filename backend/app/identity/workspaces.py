"""Moving between workspaces while signed in: switch, take an invitation, create another.

Each opens a new session for the membership entered and ends the one it came from, so a request is
always in exactly one workspace with exactly one role.
"""

from __future__ import annotations

from typing import Any

from app.audit.recorder import record
from app.identity import accounts
from app.identity import security as sec
from app.identity.service import AuthContext
from app.identity.sessions import open_session
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import not_found
from app.platform.models import AppUser

NEW_WORKSPACES_PER_HOUR = 5
HOUR = 60 * 60


def _enter(
    db: Database, auth: AuthContext, user: AppUser, session_secret: str, now: Clock
) -> tuple[dict[str, Any], str]:
    return open_session(
        db,
        user,
        session_secret=session_secret,
        request_id=auth.ctx.request_id,
        previous_session=auth.raw_session,
        now=now,
    )


def switch(
    db: Database, auth: AuthContext, workspace_id: str, *, session_secret: str, now: Clock = utc_now
) -> tuple[dict[str, Any], str]:
    with db.begin() as session:
        mine = accounts.memberships(session, auth.email, "active")
        user = next((u for u in mine if u.workspace_id == workspace_id), None)
    if user is None:
        raise not_found("The workspace")
    return _enter(db, auth, user, session_secret, now)


def join(
    db: Database, auth: AuthContext, invite_id: str, *, session_secret: str, now: Clock = utc_now
) -> tuple[dict[str, Any], str]:
    with db.begin() as session:
        accounts.lock(session, auth.email)
        invite = accounts.open_invite(session, auth.email, invite_id, now())
        user = accounts.take_invite(
            session, invite, password_hash=None, method="password", moment=now()
        )
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, auth.ctx.request_id)
        record(session, ctx, "invite-accepted", ref=("user", user.user_id), now=now)
    return _enter(db, auth, user, session_secret, now)


def create(
    db: Database, auth: AuthContext, name: str, *, session_secret: str, now: Clock = utc_now
) -> tuple[dict[str, Any], str]:
    name = accounts.valid_name(name)
    rate_limit.enforce(
        db, f"workspace:account:{sec.sha256_hex(auth.email)}", NEW_WORKSPACES_PER_HOUR, HOUR, now
    )
    with db.begin() as session:
        accounts.lock(session, auth.email)
        current = accounts.memberships(session, auth.email, "active")[0]
        user = accounts.add_member(
            session,
            workspace_id=accounts.new_workspace(session, name, now()),
            email=auth.email,
            role="owner",
            methods=list(current.sign_in_methods),
            password_hash=current.password_hash,
            moment=now(),
        )
        ctx = WorkspaceContext(user.workspace_id, user.user_id, "owner", auth.ctx.request_id)
        record(session, ctx, "sign-up", ref=("user", user.user_id), now=now)
    return _enter(db, auth, user, session_secret, now)
