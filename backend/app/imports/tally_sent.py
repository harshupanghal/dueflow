"""What the program beside Tally handed in: kept, encrypted, until a person uses it.

Only the newest of each kind is kept. It is read once when it arrives, so that the program can say
at once what is wrong, and it changes nothing before somebody in the workspace takes it over.
"""

from __future__ import annotations

import base64
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connections import tally_key, vault
from app.documents import tally
from app.documents.csv_table import LineFileError
from app.fulfilment import tally_draft
from app.inventory.imports import import_stock
from app.inventory.line_files import read_stock
from app.platform import rate_limit
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import conflict, validation_failed
from app.platform.models import TallyDelivery
from app.rules.dates import india_today
from app.settings import Settings

HOUR = 60 * 60
PER_HOUR = 60
NAME = "Tally"


def _rows(kind: str, data: bytes) -> int:
    if not tally.is_tally(data):
        raise validation_failed(
            "file", "Tally did not answer with its records. Is your company open there?"
        )
    try:
        return len(read_stock(data) if kind == "stock" else tally.sales_orders(data))
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc


def receive(
    db: Database,
    settings: Settings,
    key: str,
    source: str,
    kind: str,
    data: bytes,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    rate_limit.enforce(db, f"tally:source:{source}", PER_HOUR * 2, HOUR, now)
    ctx, connection_id = tally_key.holder(db, settings, key, now=now)
    rate_limit.enforce(db, f"tally:connection:{connection_id}", PER_HOUR, HOUR, now)
    rows = _rows(kind, data)
    with db.begin() as session:
        old = _newest(session, ctx, kind)
        if old is not None:
            session.delete(old)
            session.flush()
        delivery_id = new_id()
        sealed = vault.seal(
            settings, ctx.workspace_id, delivery_id, {"xml": base64.b64encode(data).decode()}
        )
        session.add(
            TallyDelivery(
                delivery_id=delivery_id, workspace_id=ctx.workspace_id,
                connection_id=connection_id, kind=kind, data=sealed.data, key_id=sealed.key_id,
                nonce=sealed.nonce, row_count=rows, received_at=now(),
            )
        )  # fmt: skip
    return {"kind": kind, "rowCount": rows}


def _newest(session: Session, ctx: WorkspaceContext, kind: str) -> TallyDelivery | None:
    return session.execute(
        select(TallyDelivery)
        .where(TallyDelivery.workspace_id == ctx.workspace_id, TallyDelivery.kind == kind)
        .with_for_update()
    ).scalar_one_or_none()


def waiting(session: Session, ctx: WorkspaceContext) -> dict[str, Any]:
    found = {d.kind: d for d in scoped(session, ctx, TallyDelivery, "delivery_id").list()}
    return {
        kind: {"receivedAt": d.received_at, "rowCount": d.row_count}
        if (d := found.get(kind))
        else None
        for kind in ("stock", "orders")
    }


def _opened(
    session: Session, ctx: WorkspaceContext, settings: Settings, kind: str
) -> tuple[bytes, datetime]:
    found = _newest(session, ctx, kind)
    if found is None:
        raise conflict("nothing_sent", "Tally has sent nothing yet.")
    sealed = vault.Sealed(found.data, found.key_id, found.nonce)
    values = vault.unseal(settings, ctx.workspace_id, found.delivery_id, sealed)
    return base64.b64decode(values["xml"]), found.received_at


def stock(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> dict[str, Any]:
    """The stock Tally sent becomes a new count, true on the day it was sent."""
    with db.begin() as session:
        data, received = _opened(session, ctx, settings, "stock")
        day = india_today(received).isoformat()
        import_stock(session, ctx, filename=NAME, data=data, as_of=day, now=now)
        return {"items": len(read_stock(data)), "leftOut": 0}


def orders(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> dict[str, Any]:
    with db.begin() as session:
        data, _ = _opened(session, ctx, settings, "orders")
        return tally_draft.read(session, ctx, NAME, data, today=india_today(now()))
