"""Fixed-window rate limits kept in the database (SD-4, NFR2.3, NFR2.4).

One ``rate_counter`` row per (hashed key, window start), incremented with a single
``INSERT ... ON CONFLICT DO UPDATE ... RETURNING`` so concurrent processes cannot undercount. Keys are
hashed, so no email address or network address is stored. Counters are written in their own short
transaction so a refused request still counts.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.platform.context import Clock, utc_now
from app.platform.db import Database, rows_changed
from app.platform.errors import AppError
from app.platform.models import RateCounter


def _key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _window_start(now: datetime, window_seconds: int) -> datetime:
    epoch = int(now.timestamp())
    return datetime.fromtimestamp(epoch - epoch % window_seconds, tz=UTC)


def current_count(session: Session, key: str, window_seconds: int, now: datetime) -> int:
    count = session.execute(
        select(RateCounter.count).where(
            RateCounter.key_hash == _key_hash(key),
            RateCounter.window_start == _window_start(now, window_seconds),
        )
    ).scalar_one_or_none()
    return int(count or 0)


def hit(db: Database, key: str, window_seconds: int, now: Clock = utc_now) -> int:
    """Count one attempt for ``key`` in the current window and return the new count."""
    moment = now()
    stmt = (
        insert(RateCounter)
        .values(
            key_hash=_key_hash(key), window_start=_window_start(moment, window_seconds), count=1
        )
        .on_conflict_do_update(
            index_elements=[RateCounter.key_hash, RateCounter.window_start],
            set_={"count": RateCounter.count + 1},
        )
        .returning(RateCounter.count)
    )
    with db.begin() as session:
        return int(session.execute(stmt).scalar_one())


def limited(retry_after_seconds: int) -> AppError:
    return AppError(
        "rate_limited",
        "Too many attempts. Please wait and try again.",
        headers={"Retry-After": str(retry_after_seconds)},
    )


def enforce(db: Database, key: str, limit: int, window_seconds: int, now: Clock = utc_now) -> None:
    """Count an attempt and raise 429 when it is over the limit."""
    if hit(db, key, window_seconds, now) > limit:
        moment = now()
        remaining = window_seconds - int(moment.timestamp()) % window_seconds
        raise limited(remaining)


def is_blocked(
    db: Database, key: str, limit: int, window_seconds: int, now: Clock = utc_now
) -> bool:
    """True when ``key`` already has ``limit`` or more counted attempts in the window (nothing is counted)."""
    with db.begin() as session:
        return current_count(session, key, window_seconds, now()) >= limit


def purge_old_windows(session: Session, older_than: timedelta, now: Clock = utc_now) -> int:
    """Housekeeping for the worker: drop windows that ended long ago."""
    result = session.execute(
        delete(RateCounter).where(RateCounter.window_start < now() - older_than)
    )
    return rows_changed(result)
