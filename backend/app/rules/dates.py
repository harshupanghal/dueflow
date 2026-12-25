"""Shared date rules (fixed code, no AI, no I/O)."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

# India has no daylight saving, so a fixed offset is exact.
INDIA = timezone(timedelta(hours=5, minutes=30))
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def india_today(now: datetime) -> date:
    if now.tzinfo is None:
        raise ValueError("a time without a zone cannot be placed in India time")
    return now.astimezone(INDIA).date()


def parse_date(text: str, latest: date = date.max) -> date | None:
    """A typed ISO date up to and including ``latest``, else ``None``."""
    if not _ISO_DATE.fullmatch(text):
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed <= latest else None
