"""Stock and capacity routes: what is short or crowded, and which customer orders it touches."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, Form, UploadFile

from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.inventory import imports
from app.rules.dates import india_today
from app.signals.schemas import HoursBody, SignalsView
from app.signals.view import signals_view

router = APIRouter()

Text = Annotated[str, Form(max_length=500)]
Upload = Annotated[UploadFile, File()]


@router.get("/signals", response_model=SignalsView, name="get_signals")
def get_signals(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return signals_view(s, auth.ctx, today=india_today(clock()))


@router.post(
    "/signals/stock",
    status_code=201,
    response_model=SignalsView,
    name="import_stock_count",
    max_body_size=ONE_FILE,
)
def post_stock(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    asOf: Text,  # noqa: N803 - contract field name
) -> dict[str, Any]:
    data = file_bytes(file)
    with db.begin() as s:
        imports.import_stock(
            s, auth.ctx, filename=file.filename or "", data=data, as_of=asOf, now=clock
        )
        return signals_view(s, auth.ctx, today=india_today(clock()))


@router.post(
    "/signals/work",
    status_code=201,
    response_model=SignalsView,
    name="import_work_list",
    max_body_size=ONE_FILE,
)
def post_work(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    asOf: Text,  # noqa: N803 - contract field name
) -> dict[str, Any]:
    data = file_bytes(file)
    with db.begin() as s:
        imports.import_work(
            s, auth.ctx, filename=file.filename or "", data=data, as_of=asOf, now=clock
        )
        return signals_view(s, auth.ctx, today=india_today(clock()))


@router.put("/signals/hours", response_model=SignalsView, name="set_work_centre_hours")
def put_hours(body: HoursBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        imports.set_hours(
            s, auth.ctx, centre=body.centre, hours_per_day=body.hoursPerDay,
            days_per_week=body.daysPerWeek, now=clock,
        )  # fmt: skip
        return signals_view(s, auth.ctx, today=india_today(clock()))
