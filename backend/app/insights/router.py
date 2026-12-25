"""Overview routes: what waits for a person, and what the recorded history shows."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.identity.deps import Authed, ClockDep, DbDep
from app.insights.inbox import inbox_view
from app.insights.schemas import InboxView, PatternsView
from app.insights.view import patterns_view
from app.rules.dates import india_today

router = APIRouter()


@router.get("/insights/inbox", response_model=InboxView, name="get_inbox")
def get_inbox(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return inbox_view(s, auth.ctx, today=india_today(clock()))


@router.get("/insights/patterns", response_model=PatternsView, name="get_patterns")
def get_patterns(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return patterns_view(s, auth.ctx, today=india_today(clock()))
