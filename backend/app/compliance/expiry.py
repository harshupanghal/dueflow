"""Whether a required record is in force on a day, from its copies (pure, dates only).

A copy covers the days between the dates a person read on it. A renewal obtained early counts from
its own first day, so the end of cover is the end of the last copy that follows without a gap.
A copy nobody recorded an end date for covers nothing: DueFlow says that it is unknown.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

# Worst first: the order in which records are listed.
STATUSES = ("missing", "expired", "not-started", "unknown", "expiring", "valid")


@dataclass(frozen=True)
class Copy:
    valid_from: date | None  # None: no first day recorded, so it counts as already in force
    expires_on: date | None  # the last day it is valid
    no_expiry: bool = False  # a person said that it does not end


@dataclass(frozen=True)
class Standing:
    status: str
    on: date | None = None  # the day it ends, ended or starts
    days: int | None = None  # days from today to that day; negative when it is past


def _at(status: str, day: date, today: date) -> Standing:
    return Standing(status, day, (day - today).days)


def _covers(copy: Copy, day: date) -> bool:
    if copy.valid_from is not None and copy.valid_from > day:
        return False
    return copy.no_expiry or (copy.expires_on is not None and copy.expires_on >= day)


def _covered_until(copies: Sequence[Copy], today: date) -> date | None:
    """The last covered day without a gap; ``date.max`` when cover does not end, ``None`` if none."""
    last, day = None, today
    while covering := [c for c in copies if _covers(c, day)]:
        if any(c.no_expiry for c in covering):
            return date.max
        last = max(c.expires_on for c in covering if c.expires_on is not None)
        if last == date.max:
            return last
        day = last + timedelta(days=1)
    return last


def standing(copies: Sequence[Copy], today: date, remind_days: int) -> Standing:
    if not copies:
        return Standing("missing")
    until = _covered_until(copies, today)
    if until == date.max:
        return Standing("valid")
    if until is not None:
        near = (until - today).days <= remind_days
        return _at("expiring" if near else "valid", until, today)
    if any(c.expires_on is None and not c.no_expiry for c in copies):
        return Standing("unknown")
    starts = [c.valid_from for c in copies if c.valid_from is not None and c.valid_from > today]
    if starts:
        return _at("not-started", min(starts), today)
    ended = max(c.expires_on for c in copies if c.expires_on is not None)
    return _at("expired", ended, today)
