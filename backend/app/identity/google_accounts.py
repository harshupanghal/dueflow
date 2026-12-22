"""Google sign-in, account side (FR1.2): which DueFlow account a verified Google address opens.

Google has verified the address, so an existing unverified account is verified on the spot. An
address with no account gets a new workspace (FR1.4) only when the person came from sign-up and
named it; from the sign-in page the answer asks them to create a workspace, so no workspace is ever
named for them. A removed member is refused like a wrong password.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update

from app.audit.recorder import record
from app.identity import security as sec
from app.identity.sessions import open_session
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database
from app.platform.errors import AppError, validation_failed
from app.platform.models import AppUser, VerificationToken, Workspace

FIFTEEN_MINUTES = 15 * 60
SOURCE_LIMIT = 20


def _with_google(methods: list[str]) -> list[str]:
    return methods if "google" in methods else [*methods, "google"]


def _find_or_create(
    db: Database, email: str, workspace_name: str, request_id: str, now: Clock
) -> AppUser:
    with db.begin() as session:
        user = session.execute(
            select(AppUser).where(AppUser.email == email).with_for_update()
        ).scalar_one_or_none()
        moment = now()
        if user is None:
            if not workspace_name:
                raise validation_failed(
                    "workspaceName",
                    "There is no DueFlow account for this Google address yet. "
                    "Create a workspace to sign up.",
                )
            workspace = Workspace(workspace_id=new_id(), name=workspace_name, created_at=moment)
            session.add(workspace)
            session.flush()
            user = AppUser(
                user_id=new_id(),
                workspace_id=workspace.workspace_id,
                email=email,
                role="owner",
                status="active",
                sign_in_methods=["google"],
                # No password: an unguessable one, replaceable through "Forgot your password?".
                password_hash=sec.hash_password(sec.new_token()),
                email_verified_at=moment,
                created_at=moment,
            )
            session.add(user)
            session.flush()
            ctx = WorkspaceContext(workspace.workspace_id, user.user_id, "owner", request_id)
            record(session, ctx, "sign-up", ref=("user", user.user_id), now=now)
            record(session, ctx, "email-verified", ref=("user", user.user_id), now=now)
            return user
        if user.status == "removed":
            raise AppError("unauthenticated", "This Google account cannot sign in to DueFlow.")
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        if user.status == "unverified":
            user.status = "active"
            user.email_verified_at = moment
            session.execute(
                update(VerificationToken)
                .where(
                    VerificationToken.user_id == user.user_id, VerificationToken.used_at.is_(None)
                )
                .values(expires_at=moment)
            )
            record(session, ctx, "email-verified", ref=("user", user.user_id), now=now)
        user.sign_in_methods = _with_google(list(user.sign_in_methods or []))
        return user


def google_sign_in(
    db: Database,
    *,
    email: str,
    workspace_name: str | None,
    session_secret: str,
    source: str,
    request_id: str,
    previous_session: str | None,
    now: Clock = utc_now,
) -> tuple[dict[str, Any], str]:
    """Return the Me body and the raw session cookie value for the account ``email`` opens."""
    rate_limit.enforce(db, f"google:source:{source}", SOURCE_LIMIT, FIFTEEN_MINUTES, now)
    name = (workspace_name or "").strip()
    if workspace_name is not None and not 1 <= len(name) <= 120:
        raise validation_failed("workspaceName", "Enter a name of 1 to 120 characters.")
    user = _find_or_create(db, email, name, request_id, now)
    return open_session(
        db,
        user,
        session_secret=session_secret,
        request_id=request_id,
        previous_session=previous_session,
        now=now,
    )
