"""The outside accounts of a workspace: one of each kind, added and removed by an Owner.

A connection holds keys, so only its name, its age and how it last went are ever shown.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.connections import vault
from app.connections.calls import ProviderError
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import conflict
from app.platform.models import Connection
from app.settings import Settings

HOUR = 60 * 60
USES_PER_HOUR = 120
NAMES = {
    "zoho": "Zoho Books",
    "razorpay": "Razorpay",
    "gst-check": "GST number check",
    "mailbox": "The mailbox",
    "tally": "Tally",
}


@dataclass
class Opened:
    """A connection in use. ``changed`` keeps new values, such as a fresh short-lived token."""

    connection_id: str
    label: str
    values: dict[str, str]
    changed: dict[str, str] = field(default_factory=dict)


def _row(
    session: Session, ctx: WorkspaceContext, kind: str, *, lock: bool = False
) -> Connection | None:
    wanted = select(Connection).where(
        Connection.workspace_id == ctx.workspace_id, Connection.kind == kind
    )
    return session.execute(wanted.with_for_update() if lock else wanted).scalar_one_or_none()


def _keep(row: Connection, sealed: vault.Sealed) -> None:
    row.secret, row.key_id, row.nonce = sealed.data, sealed.key_id, sealed.nonce


def _opened(row: Connection, settings: Settings) -> Opened:
    sealed = vault.Sealed(row.secret, row.key_id, row.nonce)
    values = vault.unseal(settings, row.workspace_id, row.connection_id, sealed)
    return Opened(row.connection_id, row.label, values)


def listing(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    rows = scoped(session, ctx, Connection, "connection_id").list(order_by=Connection.added_at)
    return [
        {
            "kind": r.kind,
            "label": r.label,
            "addedAt": r.added_at,
            "lastUsedAt": r.last_used_at,
            "lastProblem": r.last_problem,
        }
        for r in rows
    ]


def save(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    label: str,
    values: dict[str, str],
    *,
    now: Clock = utc_now,
) -> str:
    """Add the connection, or put new keys in place of the ones it had. Returns its id."""
    with db.begin() as session:
        row = _row(session, ctx, kind, lock=True)
        if row is None:
            row = Connection(connection_id=new_id(), workspace_id=ctx.workspace_id, kind=kind)
            session.add(row)
        _keep(row, vault.seal(settings, ctx.workspace_id, row.connection_id, values))
        row.label = " ".join(label.split())[:160]
        row.added_by, row.added_at = ctx.user_id or "", now()
        row.last_used_at, row.last_problem = None, None
        session.flush()
        record(session, ctx, "connection-added", ref=("connection", row.connection_id), now=now)
        return row.connection_id


def remove(
    db: Database, ctx: WorkspaceContext, settings: Settings, kind: str, *, now: Clock = utc_now
) -> dict[str, str]:
    """Forget the keys and return them once more, so that the provider can be told to as well."""
    with db.begin() as session:
        row = _row(session, ctx, kind, lock=True)
        if row is None:
            raise conflict("not_connected", f"{NAMES[kind]} is not connected.")
        try:
            values = _opened(row, settings).values
        except vault.VaultError:
            values = {}  # keys that no longer open can still be removed
        record(session, ctx, "connection-removed", ref=("connection", row.connection_id), now=now)
        session.delete(row)
        return values


def rename(
    db: Database, ctx: WorkspaceContext, kind: str, label: str, *, now: Clock = utc_now
) -> None:
    with db.begin() as session:
        row = _row(session, ctx, kind, lock=True)
        if row is not None:
            row.label = " ".join(label.split())[:160]
            ref = ("connection", row.connection_id)
            record(session, ctx, "connection-changed", ref=ref, now=now)


def _finish(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    opened: Opened,
    problem: str | None,
    now: Clock,
) -> None:
    with db.begin() as session:
        row = _row(session, ctx, kind, lock=True)
        if row is None or row.connection_id != opened.connection_id:
            return  # removed while it was in use
        row.last_used_at, row.last_problem = now(), problem
        now_kept = _opened(row, settings).values if opened.changed else {}
        if opened.changed and now_kept.get("refreshToken") == opened.values.get("refreshToken"):
            values = {**now_kept, **opened.changed}  # connected again meanwhile: nothing to keep
            _keep(row, vault.seal(settings, ctx.workspace_id, row.connection_id, values))


@contextmanager
def in_use(
    db: Database, ctx: WorkspaceContext, settings: Settings, kind: str, *, now: Clock = utc_now
) -> Iterator[Opened]:
    """Open the keys for one task, and note afterwards how it went. No transaction stays open
    while the provider is asked."""
    with db.begin() as session:
        row = _row(session, ctx, kind)
        if row is None:
            raise conflict(
                "not_connected",
                f"{NAMES[kind]} is not connected. An Owner can connect it under Settings, "
                "Connected accounts.",
            )
        opened = _opened(row, settings)
    key = f"connection:{kind}:workspace:{ctx.workspace_id}"
    rate_limit.enforce(db, key, USES_PER_HOUR, HOUR, now)
    problem = None
    try:
        yield opened
    except ProviderError as exc:
        problem = exc.message[:300]
        raise
    finally:
        _finish(db, ctx, settings, kind, opened, problem, now)
