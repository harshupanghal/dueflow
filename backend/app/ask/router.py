"""Question route: plain words in, figures and their records out. Read-only, no AI."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.ask.schemas import AskBody, AskView, ExamplesView
from app.ask.service import ask_view, examples_view
from app.identity.deps import Authed, ClockDep, DbDep
from app.rules.dates import india_today

router = APIRouter()


@router.get("/ask/examples", response_model=ExamplesView, name="list_question_examples")
def get_examples(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return examples_view(s, auth.ctx, today=india_today(clock()))


@router.post("/ask", response_model=AskView, name="ask_question")
def post_question(body: AskBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    """A POST, so what a person asks stays out of addresses and server logs."""
    with db.begin() as s:
        return ask_view(s, auth.ctx, body.question, today=india_today(clock()))
