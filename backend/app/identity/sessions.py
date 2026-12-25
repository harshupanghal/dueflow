"""Opening a session (BR1.4): the one place a session row and its cookie value are created.

Used by password sign-in, by Google sign-in and when changing workspace, so each ends earlier
sessions, audits the sign-in and answers with the same Me body.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import Response
from sqlalchemy import delete, update
from sqlalchemy.orm import Session as DbSession

from app.audit.recorder import record
from app.identity import accounts
from app.identity import security as sec
from app.platform.context import Clock, WorkspaceContext
from app.platform.db import Database
from app.platform.models import AppUser, Session, Workspace


def me_body(
    session: DbSession, user: AppUser, workspace: Workspace, csrf: str | None, now: Clock
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "userId": user.user_id,
        "email": user.email,
        "name": user.display_name,
        "signInMethods": list(user.sign_in_methods),
        "role": user.role,
        "workspaceId": user.workspace_id,
        "workspaceName": workspace.name,
        "workspaces": accounts.workspace_views(session, user.email),
        "invitations": accounts.invitation_views(session, user.email, now()),
        "erasedAt": accounts.erased_at(workspace.closed_at),
        "allowedActions": accounts.allowed_to(user),
        "aiProcessingEnabled": workspace.ai_processing_enabled,
    }
    if csrf is not None:
        body["csrfToken"] = csrf
    return body


def open_session(
    db: Database,
    user: AppUser,
    *,
    session_secret: str,
    request_id: str,
    previous_session: str | None,
    now: Clock,
) -> tuple[dict[str, Any], str]:
    """Return the Me body and the raw session cookie value for an active ``user``."""
    raw = sec.new_token()
    moment = now()
    with db.begin() as session:
        if previous_session:
            session.execute(
                delete(Session).where(Session.session_id == sec.sha256_hex(previous_session))
            )
        session.execute(delete(Session).where(Session.user_id == user.user_id))  # earlier end
        session.add(
            Session(
                session_id=sec.sha256_hex(raw),
                user_id=user.user_id,
                workspace_id=user.workspace_id,
                csrf_token_hash=sec.sha256_hex(sec.csrf_for(session_secret, raw)),
                created_at=moment,
                last_seen_at=moment,
                expires_at=moment + timedelta(hours=sec.SESSION_ABSOLUTE_HOURS),
            )
        )
        session.execute(
            update(AppUser).where(AppUser.user_id == user.user_id).values(last_used_at=moment)
        )
        workspace = session.get(Workspace, user.workspace_id)
        assert workspace is not None
        ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, request_id)
        record(session, ctx, "sign-in", ref=("user", user.user_id), now=now)
        return me_body(session, user, workspace, sec.csrf_for(session_secret, raw), now), raw


def set_session_cookie(response: Response, raw: str, *, secure: bool) -> None:
    response.set_cookie(
        sec.SESSION_COOKIE,
        raw,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=sec.SESSION_ABSOLUTE_HOURS * 3600,
        path="/",
    )
