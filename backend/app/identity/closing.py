"""The Owner's settings of a workspace: its name, deleting it, and taking that back.

Deleting closes the workspace for everybody at once and erases it seven days later
(``lifecycle/erase.py``). Until then an Owner can restore it, exactly as it was.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete

from app.audit.recorder import record
from app.identity import accounts
from app.identity.service import AuthContext, me
from app.identity.sessions import open_session
from app.platform.authz import is_allowed
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import forbidden, not_found, validation_failed
from app.platform.models import Session, Workspace


def rename(db: Database, auth: AuthContext, name: str, *, now: Clock = utc_now) -> dict[str, Any]:
    name = accounts.valid_name(name)
    with db.begin() as session:
        workspace = session.get(Workspace, auth.ctx.workspace_id, with_for_update=True)
        assert workspace is not None
        if workspace.name != name:
            workspace.name = name
            ref = ("workspace", workspace.workspace_id)
            record(session, auth.ctx, "workspace-renamed", ref=ref, now=now)
    return me(db, auth, now=now)


def close(
    db: Database, auth: AuthContext, confirm_name: str, *, session_secret: str, now: Clock = utc_now
) -> tuple[dict[str, Any], str]:
    """End every session of the workspace; the person goes on in another one if they have it."""
    with db.begin() as session:
        workspace = session.get(Workspace, auth.ctx.workspace_id, with_for_update=True)
        assert workspace is not None
        if confirm_name.strip() != workspace.name:
            raise validation_failed("confirmName", "Type the name of the workspace exactly.")
        if workspace.closed_at is None:
            workspace.closed_at = now()
            ref = ("workspace", workspace.workspace_id)
            record(session, auth.ctx, "workspace-closed", ref=ref, now=now)
        session.execute(delete(Session).where(Session.workspace_id == workspace.workspace_id))
        session.flush()
        user = accounts.memberships(session, auth.email, "active")[0]
    return open_session(
        db,
        user,
        session_secret=session_secret,
        request_id=auth.ctx.request_id,
        previous_session=None,
        now=now,
    )


def restore(
    db: Database, auth: AuthContext, workspace_id: str, *, session_secret: str, now: Clock = utc_now
) -> tuple[dict[str, Any], str]:
    with db.begin() as session:
        mine = accounts.memberships(session, auth.email, "active")
        user = next((u for u in mine if u.workspace_id == workspace_id), None)
        workspace = session.get(Workspace, workspace_id, with_for_update=True)
        if user is None or workspace is None:
            raise not_found("The workspace")
        ctx = WorkspaceContext(workspace_id, user.user_id, user.role, auth.ctx.request_id)
        if not is_allowed(ctx, "manage-workspace"):
            raise forbidden()
        gone = accounts.erased_at(workspace.closed_at)
        if gone is not None:
            if gone <= now():
                raise not_found("The workspace")
            workspace.closed_at = None
            ref = ("workspace", workspace_id)
            record(session, ctx, "workspace-restored", ref=ref, now=now)
    return open_session(
        db,
        user,
        session_secret=session_secret,
        request_id=auth.ctx.request_id,
        previous_session=auth.raw_session,
        now=now,
    )
