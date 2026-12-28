"""Routes for the program beside Tally, and for using what it sent."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Header, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.audit.gate import authorize
from app.connections import tally_key
from app.connections.router import ConnectionsView, connections_view
from app.documents.upload import ONE_FILE
from app.fulfilment.schemas import TallyDraft
from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep, source_of
from app.imports import tally_sent
from app.imports.schemas import StockAdded

router = APIRouter()
PROGRAM = Path(__file__).with_name("program") / "dueflow_tally.py"


class TallyKey(ConnectionsView):
    key: str  # shown this once


class TallyReceived(BaseModel):
    kind: Literal["stock", "orders"]
    rowCount: int  # noqa: N815 - contract field names


class TallyWaiting(BaseModel):
    receivedAt: datetime  # noqa: N815
    rowCount: int  # noqa: N815


class TallySent(BaseModel):
    stock: TallyWaiting | None
    orders: TallyWaiting | None


@router.post("/connections/tally", status_code=201, response_model=TallyKey, name="make_tally_key")
def make_key(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    key = tally_key.make(db, auth.ctx, settings, now=clock)
    return {**connections_view(db, auth.ctx, settings), "key": key}


@router.get("/connections/tally/program", name="get_tally_program")
def get_program(auth: Authed) -> FileResponse:
    return FileResponse(PROGRAM, media_type="text/x-python", filename=PROGRAM.name)


@router.post(
    "/tally/{kind}",
    status_code=201,
    response_model=TallyReceived,
    name="receive_from_tally",
    max_body_size=ONE_FILE,
)
def receive(
    kind: Literal["stock", "orders"],
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
    data: Annotated[bytes, Body(media_type="application/octet-stream")],
    authorization: Annotated[str, Header(max_length=300)] = "",
) -> dict[str, Any]:
    """For the program, not for a browser: it has no session, only the key it was given."""
    key = authorization.removeprefix("Bearer ").strip()
    return tally_sent.receive(db, settings, key, source_of(request), kind, data, now=clock)


@router.get("/connections/tally/sent", response_model=TallySent, name="list_tally_sent")
def list_sent(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return tally_sent.waiting(s, auth.ctx)


@router.post(
    "/connections/tally/stock", status_code=201, response_model=StockAdded, name="use_tally_stock"
)
def use_stock(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    return tally_sent.stock(db, auth.ctx, settings, now=clock)


@router.post(
    "/connections/tally/orders/drafts", response_model=TallyDraft, name="read_tally_sent_orders"
)
def read_orders(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    return tally_sent.orders(db, auth.ctx, settings, now=clock)
