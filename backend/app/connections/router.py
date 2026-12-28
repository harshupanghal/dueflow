"""Routes for the accounts a workspace is connected to. Adding, changing and removing one is for
Owners; its keys go in and never come out."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.audit.gate import authorize
from app.connections import cashfree, razorpay, service, zoho, zoho_sign_in
from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep
from app.platform.context import WorkspaceContext
from app.platform.db import Database
from app.settings import Settings

router = APIRouter()
Kind = Literal["zoho", "razorpay", "gst-check", "mailbox", "tally"]
ALWAYS = ("razorpay", "gst-check", "mailbox", "tally")  # they need nothing of this server


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ZohoAnswerBody(StrictModel):
    """What Zoho put into the address it sent the person back to."""

    code: str = Field(min_length=1, max_length=500)
    state: str = Field(min_length=1, max_length=200)
    location: str = Field(default="in", max_length=10)


class CompanyBody(StrictModel):
    organisationId: str = Field(min_length=1, max_length=30)  # noqa: N815 - contract field names


class RazorpayBody(StrictModel):
    keyId: str = Field(min_length=1, max_length=60)  # noqa: N815
    keySecret: SecretStr = Field(min_length=1, max_length=100)  # noqa: N815


class CashfreeBody(StrictModel):
    clientId: str = Field(min_length=1, max_length=100)  # noqa: N815
    clientSecret: SecretStr = Field(min_length=1, max_length=200)  # noqa: N815


class Connection(BaseModel):
    kind: Kind
    label: str
    addedAt: datetime  # noqa: N815
    lastUsedAt: datetime | None  # noqa: N815
    lastProblem: str | None  # noqa: N815


class ConnectionsView(BaseModel):
    connections: list[Connection]
    available: list[Kind]  # what this server is set up to connect


class SignInPage(BaseModel):
    url: str


class Company(BaseModel):
    organisationId: str  # noqa: N815
    name: str


class Companies(BaseModel):
    companies: list[Company]


def connections_view(db: Database, ctx: WorkspaceContext, settings: Settings) -> dict[str, Any]:
    with db.begin() as s:
        available = [*(["zoho"] if zoho_sign_in.configured(settings) else []), *ALWAYS]
        return {"connections": service.listing(s, ctx), "available": available}


@router.get("/connections", response_model=ConnectionsView, name="list_connections")
def list_connections(auth: Authed, db: DbDep, settings: SettingsDep) -> dict[str, Any]:
    return connections_view(db, auth.ctx, settings)


@router.delete("/connections/{kind}", response_model=ConnectionsView, name="remove_connection")
def remove_connection(
    kind: Kind, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    values = service.remove(db, auth.ctx, settings, kind, now=clock)
    if kind == "zoho":
        zoho_sign_in.revoke(values)
    return connections_view(db, auth.ctx, settings)


@router.post("/connections/zoho/sign-in", response_model=SignInPage, name="start_zoho_sign_in")
def start_zoho(auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    return {"url": zoho_sign_in.start(settings, auth.ctx, now=clock)}


@router.post(
    "/connections/zoho", status_code=201, response_model=ConnectionsView, name="connect_zoho"
)
def connect_zoho(
    body: ZohoAnswerBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    zoho.connect(
        db, auth.ctx, settings,
        code=body.code, state=body.state, location=body.location, now=clock,
    )  # fmt: skip
    return connections_view(db, auth.ctx, settings)


@router.get(
    "/connections/zoho/organisations",
    response_model=Companies,
    name="list_zoho_companies_of_account",
)
def list_organisations(
    auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    found = zoho.all_companies(db, auth.ctx, settings, now=clock)
    return {"companies": [{"organisationId": i, "name": n} for i, n in found]}


@router.put(
    "/connections/zoho/organisation", response_model=ConnectionsView, name="choose_zoho_company"
)
def choose_organisation(
    body: CompanyBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    zoho.choose_company(db, auth.ctx, settings, body.organisationId, now=clock)
    return connections_view(db, auth.ctx, settings)


@router.post(
    "/connections/razorpay",
    status_code=201,
    response_model=ConnectionsView,
    name="connect_razorpay",
)
def connect_razorpay(
    body: RazorpayBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    secret = body.keySecret.get_secret_value()
    razorpay.connect(db, auth.ctx, settings, body.keyId, secret, now=clock)
    return connections_view(db, auth.ctx, settings)


@router.post(
    "/connections/gst-check",
    status_code=201,
    response_model=ConnectionsView,
    name="connect_gst_check",
)
def connect_gst_check(
    body: CashfreeBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    secret = body.clientSecret.get_secret_value()
    cashfree.connect(db, auth.ctx, settings, body.clientId, secret, now=clock)
    return connections_view(db, auth.ctx, settings)
