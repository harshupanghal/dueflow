"""Buyer, contact and case routes (C1)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from app.case import directory
from app.identity.deps import Authed, ClockDep, DbDep

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BuyerBody(StrictModel):
    name: str = Field(max_length=400)


class ContactBody(StrictModel):
    name: str = Field(max_length=400)
    email: str = Field(max_length=254)


class CaseBody(StrictModel):
    buyerId: str = Field(max_length=36)  # noqa: N815 - contract field names
    poReference: str = Field(max_length=200)  # noqa: N815
    invoiceNumber: str | None = Field(default=None, max_length=200)  # noqa: N815


@router.get("/buyers", name="list_buyers")
def list_buyers(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": directory.list_buyers(s, auth.ctx)}


@router.post("/buyers", status_code=201, name="create_buyer")
def create_buyer(body: BuyerBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return directory.create_buyer(s, auth.ctx, body.name, now=clock)


@router.post("/buyers/{buyer_id}/contacts", status_code=201, name="add_contact")
def add_contact(
    buyer_id: str, body: ContactBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        return directory.add_contact(s, auth.ctx, buyer_id, body.name, body.email, now=clock)


@router.get("/cases", name="list_cases")
def list_cases(
    auth: Authed,
    db: DbDep,
    state: str | None = Query(default=None, max_length=30),
    buyerId: str | None = Query(default=None, max_length=36),  # noqa: N803
    q: str | None = Query(default=None, max_length=100),
    cursor: str | None = Query(default=None, max_length=200),
) -> dict[str, Any]:
    with db.begin() as s:
        return directory.list_cases(s, auth.ctx, state=state, buyer_id=buyerId, q=q, cursor=cursor)


@router.post("/cases", status_code=201, name="create_case")
def create_case(body: CaseBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        case = directory.create_case(
            s, auth.ctx, body.buyerId, body.poReference, body.invoiceNumber, now=clock
        )
        return directory.case_view(case, auth.ctx.role)


@router.get("/cases/{case_id}", name="get_case")
def get_case(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return directory.case_detail(s, auth.ctx, case_id)


@router.get("/cases/{case_id}/timeline", name="get_timeline")
def get_timeline(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        from app.case import service as case_service

        case_service.get_case(s, auth.ctx, case_id)
        return {"items": directory.timeline_view(s, auth.ctx, case_id)}
