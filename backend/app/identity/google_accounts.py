"""Google sign-in, account side (FR1.2): which membership a verified Google address opens.

Google has verified the address, so an account that was never verified is verified on the spot, and
the password somebody set before that stops working. An address with no account gets a new workspace
(FR1.4) only once the person has named it, or joins the workspace that invited it; until then the
answer says what is possible, so no workspace is ever named for them.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session as DbSession

from app.audit.recorder import record
from app.identity import accounts
from app.identity.sessions import open_session
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import AppUser

FIFTEEN_MINUTES = 15 * 60
SOURCE_LIMIT = 20


def _no_account(session: DbSession, email: str, now: Clock) -> AppError:
    return AppError(
        "validation_failed",
        "There is no DueFlow account for this Google address yet. Create a workspace to sign up.",
        {
            "fields": ["workspaceName"],
            "reason": "no_account",
            "email": email,
            "invitations": accounts.invitation_views(session, email, now()),
        },
    )


def _recognise(session: DbSession, email: str, request_id: str, now: Clock) -> AppUser | None:
    """The membership to open for a known address, verified and linked to Google."""
    known = accounts.memberships(session, email, "active", "unverified")
    if not known:
        return None
    waiting = [u for u in known if u.status == "unverified"]
    if waiting:
        accounts.prove_address(session, email, accounts.unguessable_password(), now())
        for user in waiting:
            user.sign_in_methods = []
            ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
            record(session, ctx, "email-verified", ref=("user", user.user_id), now=now)
    for user in known:
        if "google" not in user.sign_in_methods:
            user.sign_in_methods = [*user.sign_in_methods, "google"]
    return known[0]


def _find_or_create(
    db: Database, email: str, name: str | None, invite_id: str | None, request_id: str, now: Clock
) -> AppUser:
    with db.begin() as session:
        accounts.lock(session, email)
        user = _recognise(session, email, request_id, now)
        if invite_id is not None:
            invite = accounts.open_invite(session, email, invite_id, now())
            password_hash = None if user else accounts.unguessable_password()
            user = accounts.take_invite(
                session, invite, password_hash=password_hash, method="google", moment=now()
            )
            ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
            record(session, ctx, "invite-accepted", ref=("user", user.user_id), now=now)
        if user is not None:
            return user
        if name is None:
            raise _no_account(session, email, now)
        user = accounts.add_member(
            session,
            workspace_id=accounts.new_workspace(session, name, now()),
            email=email,
            role="owner",
            methods=["google"],
            password_hash=accounts.unguessable_password(),
            moment=now(),
        )
        ctx = WorkspaceContext(user.workspace_id, user.user_id, "owner", request_id)
        record(session, ctx, "sign-up", ref=("user", user.user_id), now=now)
        record(session, ctx, "email-verified", ref=("user", user.user_id), now=now)
        return user


def google_sign_in(
    db: Database,
    *,
    email: str,
    workspace_name: str | None,
    invite_id: str | None = None,
    session_secret: str,
    source: str,
    request_id: str,
    previous_session: str | None,
    now: Clock = utc_now,
) -> tuple[dict[str, Any], str]:
    """Return the Me body and the raw session cookie value for the account ``email`` opens."""
    rate_limit.enforce(db, f"google:source:{source}", SOURCE_LIMIT, FIFTEEN_MINUTES, now)
    name = None if workspace_name is None else accounts.valid_name(workspace_name)
    user = _find_or_create(db, email, name, invite_id, request_id, now)
    return open_session(
        db,
        user,
        session_secret=session_secret,
        request_id=request_id,
        previous_session=previous_session,
        now=now,
    )
