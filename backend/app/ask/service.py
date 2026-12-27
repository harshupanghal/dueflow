"""Answer a question from the records, or say plainly what was not understood. No AI."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.ask import money_answers, work_answers
from app.ask.facts import Facts, load_facts
from app.ask.kinds import KINDS, Kind
from app.ask.money_answers import Found
from app.ask.understand import Asked, Names, NotUnderstood, understand
from app.platform.context import WorkspaceContext

MAX_ROWS = 20

_ANSWERS: dict[str, Callable[[Facts, Asked], Found]] = {
    "owed": money_answers.owed,
    "owed-by": money_answers.owed,
    "time-to-pay": money_answers.time_to_pay,
    "receipts-open": money_answers.receipts_open,
    "invoiced": money_answers.invoiced,
    "received": money_answers.received,
    "price": money_answers.price,
    "orders-late": work_answers.orders_late,
    "orders-attention": work_answers.orders_attention,
    "material-short": work_answers.material_short,
    "order": work_answers.order,
    "suppliers-late": work_answers.suppliers_late,
    "approvals": work_answers.approvals,
    "cases-open": work_answers.cases_open,
    "records-due": work_answers.records_due,
    "stock": work_answers.stock,
}


def _examples(names: Names, first: Iterable[Kind] = ()) -> list[str]:
    """Questions of this workspace: one about a buyer, item or order needs one to exist."""
    shown = []
    for kind in dict.fromkeys([*first, *KINDS]):
        text = kind.example
        for type_, known in names.items():
            if f"{{{type_}}}" in text and known:
                text = text.replace(f"{{{type_}}}", next(iter(known.values())))
        if "{" not in text:
            shown.append(text)
    return shown


def examples_view(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    return {"examples": _examples(load_facts(session, ctx, today).names)}


def ask_view(
    session: Session, ctx: WorkspaceContext, question: str, *, today: date
) -> dict[str, Any]:
    facts = load_facts(session, ctx, today)
    asked = understand(question, facts.names)
    if isinstance(asked, NotUnderstood):
        return {
            "today": today.isoformat(),
            "answer": None,
            "notUnderstood": {"words": asked.words, "which": asked.which},
            "examples": _examples(facts.names, asked.kinds),
        }
    found = _ANSWERS[asked.kind.name](facts, asked)
    rows = found.pop("rows")
    return {
        "today": today.isoformat(),
        "answer": {
            "kind": asked.kind.name, **found, "rows": rows[:MAX_ROWS], "total": len(rows)
        },
        "notUnderstood": None,
        "examples": _examples(facts.names),
    }  # fmt: skip
