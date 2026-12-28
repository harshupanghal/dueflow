"""Routes for the GST numbers of buyers and vendors."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.gst import numbers
from app.gst.schemas import GstNumber
from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep

router = APIRouter()
Kind = Literal["buyer", "vendor"]


class GstNumberBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gstNumber: str = Field(max_length=30)  # noqa: N815 - contract field names


class GstNumberView(BaseModel):
    gst: GstNumber | None


@router.put("/gst-numbers/{kind}/{company_id}", response_model=GstNumberView, name="set_gst_number")
def set_gst_number(
    kind: Kind, company_id: str, body: GstNumberBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        kept = numbers.keep_number(s, auth.ctx, kind, company_id, body.gstNumber, now=clock)
        return {"gst": kept}


@router.post(
    "/gst-numbers/{kind}/{company_id}/check",
    response_model=GstNumberView,
    name="check_gst_number",
)
def check_gst_number(
    kind: Kind, company_id: str, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    return {"gst": numbers.check_number(db, auth.ctx, settings, kind, company_id, now=clock)}
