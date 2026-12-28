"""Routes for receipts read from a connected account."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query

from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep
from app.imports import receipts
from app.imports.schemas import OutsideReceipts, ReceiptsAdded, ReceiptsBody

router = APIRouter()
Kind = Literal["zoho", "razorpay"]


@router.get(
    "/connections/{kind}/receipts", response_model=OutsideReceipts, name="list_outside_receipts"
)
def list_receipts(
    kind: Kind,
    month: Annotated[str, Query(max_length=10)],
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    return receipts.month_of(db, auth.ctx, settings, kind, month, now=clock)


@router.post(
    "/connections/{kind}/receipts",
    status_code=201,
    response_model=ReceiptsAdded,
    name="add_outside_receipts",
)
def add_receipts(
    kind: Kind,
    body: ReceiptsBody,
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> dict[str, Any]:
    return receipts.add(db, auth.ctx, settings, kind, body.month, body.receiptIds, now=clock)
