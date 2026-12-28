"""The key of the program that runs beside Tally and sends what it reads there.

DueFlow never connects to Tally: that would need a door open into the office. The program connects
outwards with this key, which can do one thing only, hand something in. The key is shown once; only
its hash is kept.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from app.connections import service, vault
from app.platform.context import Clock, WorkspaceContext, system_context, utc_now
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import Connection, Workspace
from app.settings import Settings

KIND = "tally"
_REFUSED = "This key is not valid any more. Make a new one in DueFlow under Settings."


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def make(db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now) -> str:
    """A new key; the one before stops working."""
    secret = secrets.token_urlsafe(32)
    label = "the program beside Tally"
    connection_id = service.save(db, ctx, settings, KIND, label, {"hash": _hash(secret)}, now=now)
    return f"{connection_id}.{secret}"


def holder(
    db: Database, settings: Settings, key: str, *, now: Clock = utc_now
) -> tuple[WorkspaceContext, str]:
    """The workspace a key belongs to and its connection."""
    connection_id, _, secret = key.partition(".")
    with db.begin() as session:
        row = session.get(Connection, connection_id) if len(key) <= 200 else None
        kept = "" if row is None or row.kind != KIND else _kept(settings, row)
        if row is None or not hmac.compare_digest(kept.encode(), _hash(secret).encode()):
            raise AppError("unauthenticated", _REFUSED)
        workspace = session.get(Workspace, row.workspace_id)
        if workspace is None or workspace.closed_at is not None:
            raise AppError("unauthenticated", _REFUSED)
        row.last_used_at, row.last_problem = now(), None
        return system_context(row.workspace_id), row.connection_id


def _kept(settings: Settings, row: Connection) -> str:
    sealed = vault.Sealed(row.secret, row.key_id, row.nonce)
    return vault.unseal(settings, row.workspace_id, row.connection_id, sealed)["hash"]
