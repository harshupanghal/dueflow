"""An address and its workspaces: the one place that reads or changes memberships by address.

A row in ``app_user`` is one person in one workspace. The address is the account: every membership
of an address carries the same password and the same proof that the address is theirs, so both are
only ever changed here, for all of them, under ``lock``.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session as DbSession

from app.identity import security as sec
from app.platform.authz import is_allowed
from app.platform.context import WorkspaceContext, new_id
from app.platform.errors import validation_failed
from app.platform.invite_models import Invite
from app.platform.models import AppUser, VerificationToken, Workspace

ERASED_AFTER = timedelta(days=7)


def lock(session: DbSession, email: str) -> None:
    """Two requests for one address take turns until the transaction ends."""
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(email, 0))))


def memberships(session: DbSession, email: str, *statuses: str) -> list[AppUser]:
    """The address's memberships in the given states, the last used first; one in a workspace that
    is being deleted comes after all others."""
    return list(
        session.execute(
            select(AppUser)
            .join(Workspace, Workspace.workspace_id == AppUser.workspace_id)
            .where(AppUser.email == email, AppUser.status.in_(statuses))
            .order_by(
                Workspace.closed_at.is_not(None),
                AppUser.last_used_at.desc().nulls_last(),
                AppUser.created_at,
                AppUser.user_id,
            )
        ).scalars()
    )


def main_membership(session: DbSession, email: str) -> AppUser | None:
    """The one to open at sign-in: active before unverified before removed."""
    for status in ("active", "unverified", "removed"):
        if found := memberships(session, email, status):
            return found[0]
    return None


def set_password(session: DbSession, email: str, password_hash: str) -> None:
    session.execute(
        update(AppUser).where(AppUser.email == email).values(password_hash=password_hash)
    )


def set_display_name(session: DbSession, email: str, name: str | None) -> None:
    session.execute(update(AppUser).where(AppUser.email == email).values(display_name=name))


def prove_address(session: DbSession, email: str, password_hash: str, moment: datetime) -> None:
    """Whoever asks now has shown that the address is theirs. A password that was set before that
    may be somebody else's, so it is replaced, and the links mailed earlier end."""
    waiting = memberships(session, email, "unverified")
    for user in waiting:
        user.status, user.email_verified_at = "active", moment
    session.execute(
        update(VerificationToken)
        .where(
            VerificationToken.user_id.in_([u.user_id for u in waiting]),
            VerificationToken.used_at.is_(None),
        )
        .values(expires_at=moment)
    )
    session.flush()
    set_password(session, email, password_hash)


def valid_name(name: str) -> str:
    name = name.strip()
    if not 1 <= len(name) <= 120:
        raise validation_failed("workspaceName", "Enter a name of 1 to 120 characters.")
    return name


def add_member(
    session: DbSession,
    *,
    workspace_id: str,
    email: str,
    role: str,
    methods: list[str],
    password_hash: str,
    moment: datetime,
    verified: bool = True,
) -> AppUser:
    """Add the address to the workspace, or bring back the row of someone removed from it."""
    user = session.execute(
        select(AppUser).where(AppUser.email == email, AppUser.workspace_id == workspace_id)
    ).scalar_one_or_none()
    if user is None:
        user = AppUser(user_id=new_id(), workspace_id=workspace_id, email=email, created_at=moment)
        session.add(user)
    user.role = role
    user.status = "active" if verified else "unverified"
    user.email_verified_at = moment if verified else None
    user.sign_in_methods, user.password_hash = methods, password_hash
    user.display_name = session.execute(
        select(AppUser.display_name)
        .where(AppUser.email == email, AppUser.display_name.is_not(None))
        .limit(1)
    ).scalar_one_or_none()
    session.flush()
    return user


def new_workspace(session: DbSession, name: str, moment: datetime) -> str:
    workspace = Workspace(workspace_id=new_id(), name=name, created_at=moment)
    session.add(workspace)
    session.flush()
    return workspace.workspace_id


def take_invite(
    session: DbSession, invite: Invite, *, password_hash: str | None, method: str, moment: datetime
) -> AppUser:
    """Join the invited workspace. ``password_hash`` is needed only when the address has no active
    membership yet; otherwise the account's own password goes on."""
    active = memberships(session, invite.email, "active")
    if active:
        methods, password_hash = list(active[0].sign_in_methods), active[0].password_hash
    else:
        assert password_hash is not None
        prove_address(session, invite.email, password_hash, moment)
        methods = [method]
    invite.status = "accepted"
    return add_member(
        session,
        workspace_id=invite.workspace_id,
        email=invite.email,
        role=invite.role,
        methods=methods,
        password_hash=password_hash,
        moment=moment,
    )


def is_closed(session: DbSession, workspace_id: str) -> bool:
    workspace = session.get(Workspace, workspace_id)
    return workspace is None or workspace.closed_at is not None


def erased_at(closed_at: datetime | None) -> datetime | None:
    """When everything in a workspace that is being deleted goes for good."""
    return None if closed_at is None else closed_at + ERASED_AFTER


def allowed_to(user: AppUser) -> list[str]:
    """What the person may do with the workspace itself."""
    ctx = WorkspaceContext(user.workspace_id, user.user_id, user.role, "")
    return [a for a in ("manage-workspace", "manage-sources") if is_allowed(ctx, a)]


def open_invites(session: DbSession, email: str, moment: datetime) -> list[tuple[Invite, str]]:
    """Invitations the address can still take, each with its workspace's name."""
    rows = session.execute(
        select(Invite, Workspace.name)
        .join(Workspace, Workspace.workspace_id == Invite.workspace_id)
        .where(
            Invite.email == email,
            Invite.status == "pending",
            Invite.expires_at > moment,
            Workspace.closed_at.is_(None),
        )
        .order_by(Invite.created_at, Invite.invite_id)
    )
    return [(invite, name) for invite, name in rows]


def open_invite(session: DbSession, email: str, invite_id: str, moment: datetime) -> Invite:
    """The invitation, only if it was sent to this address and can still be taken."""
    invite = session.get(Invite, invite_id, with_for_update=True)
    if (
        invite is None
        or invite.email != email
        or invite.status != "pending"
        or invite.expires_at <= moment
        or is_closed(session, invite.workspace_id)
    ):
        raise validation_failed("inviteId", "This invitation is not valid or has expired.")
    return invite


def invitation_views(session: DbSession, email: str, moment: datetime) -> list[dict[str, Any]]:
    return [
        {"inviteId": invite.invite_id, "workspaceName": name, "role": invite.role}
        for invite, name in open_invites(session, email, moment)
    ]


def workspace_views(session: DbSession, email: str) -> list[dict[str, Any]]:
    users = memberships(session, email, "active")
    found = session.execute(
        select(Workspace).where(Workspace.workspace_id.in_([u.workspace_id for u in users]))
    ).scalars()
    places = {w.workspace_id: w for w in found}
    return [
        {
            "workspaceId": u.workspace_id,
            "name": places[u.workspace_id].name,
            "role": u.role,
            "erasedAt": erased_at(places[u.workspace_id].closed_at),
            "mayRestore": places[u.workspace_id].closed_at is not None
            and "manage-workspace" in allowed_to(u),
        }
        for u in users
    ]


def unguessable_password() -> str:
    """For someone who came through Google; "Forgot your password?" replaces it."""
    return sec.hash_password(sec.new_token())
