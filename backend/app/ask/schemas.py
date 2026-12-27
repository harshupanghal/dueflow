"""Typed requests and responses of the question route (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.compliance.schemas import Standing
from app.fulfilment.schemas import AttentionReason


class AskBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=200)


class RowStanding(BaseModel):
    status: Standing
    on: str | None
    days: int | None


class AnswerRow(BaseModel):
    """One record the answer was read from."""

    type: Literal["case", "order", "purchase", "statement", "record", "buyer", "stock"]
    id: str
    label: str
    who: str | None = None
    value: str | None = None  # an amount, a quantity or a number of days, as text
    unit: str | None = None  # what the value counts; null for money
    note: str | None = None
    reasons: list[AttentionReason] = []
    standing: RowStanding | None = None


class Answer(BaseModel):
    kind: str
    sentence: str
    notes: list[str]  # what is not known, or what the figure does not cover
    rows: list[AnswerRow]
    total: int  # rows there are; at most 20 are given
    page: str  # where all of them are


class NotUnderstoodView(BaseModel):
    words: list[str]  # as typed, those no question expects
    which: list[str]  # names in the records that all fit


class AskView(BaseModel):
    today: str
    answer: Answer | None
    notUnderstood: NotUnderstoodView | None  # noqa: N815
    examples: list[str]  # questions that can be asked, the closest ones first


class ExamplesView(BaseModel):
    examples: list[str]
