"""Data source routes: list, link, read again, read every day, take off."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.audit.gate import authorize
from app.identity.deps import Authed, ClockDep, DbDep
from app.sources import service

router = APIRouter()


class SourceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=200)
    kind: Literal["stock", "work"]
    url: str = Field(min_length=1, max_length=2000)


class DailyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    daily: bool


class Source(BaseModel):
    sourceId: str  # noqa: N815 - contract field names
    name: str
    kind: str
    host: str
    lastReadAt: datetime  # noqa: N815
    lastOutcome: Literal["imported", "unchanged", "failed"]  # noqa: N815
    lastDetail: str | None = None  # noqa: N815
    daily: bool  # read once a day without anyone asking


class SourcesView(BaseModel):
    sources: list[Source]


@router.get("/sources", response_model=SourcesView, name="list_sources")
def list_sources(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return service.listing(s, auth.ctx)


@router.post("/sources", status_code=201, response_model=SourcesView, name="add_source")
def add_source(body: SourceBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    return service.add(db, auth.ctx, body.name, body.kind, body.url, now=clock)


@router.post("/sources/{source_id}/read", response_model=SourcesView, name="read_source")
def read_source(source_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    return service.refresh(db, auth.ctx, source_id, now=clock)


@router.put("/sources/{source_id}/daily", response_model=SourcesView, name="set_source_daily")
def set_source_daily(
    source_id: str, body: DailyBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    return service.set_daily(db, auth.ctx, source_id, body.daily, now=clock)


@router.delete("/sources/{source_id}", response_model=SourcesView, name="remove_source")
def remove_source(source_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    return service.remove(db, auth.ctx, source_id, now=clock)
