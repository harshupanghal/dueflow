"""Declarative base and the helpers every table module shares."""

from __future__ import annotations

from sqlalchemy import (
    JSON,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase

JsonType = JSON().with_variant(JSONB(), "postgresql")

CASE_STATES = (
    "new",
    "documents-ready",
    "values-review",
    "ready-for-checks",
    "checks-complete",
    "awaiting-approval",
    "sent",
    "accepted",
    "closed",
)


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} in ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass
