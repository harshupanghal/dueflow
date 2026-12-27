"""Read a sheet once a day, for the links an Owner turned this on for.

The worker calls ``read_next`` about once a minute and it takes one sheet at a time, so a slow link
holds nothing else up for long. The day is written down before the link is opened: two workers cannot
read the same sheet, and a sheet that breaks the reading is tried again tomorrow, not every minute.
"""

from __future__ import annotations

from sqlalchemy import or_, select

from app.platform.context import Clock, WorkspaceContext, system_context, utc_now
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.logging import log_error
from app.platform.models import DataSource, Workspace
from app.rules.dates import INDIA, india_today
from app.sources import service

FROM_HOUR = 6  # India time: before the working day, after the evening's changes


def _claim(db: Database, now: Clock) -> tuple[WorkspaceContext, str] | None:
    today = india_today(now())
    with db.begin() as session:
        row = session.execute(
            select(DataSource)
            .join(Workspace, Workspace.workspace_id == DataSource.workspace_id)
            .where(
                DataSource.daily.is_(True),
                Workspace.closed_at.is_(None),
                or_(DataSource.daily_tried_on.is_(None), DataSource.daily_tried_on < today),
            )
            .order_by(DataSource.added_at, DataSource.source_id)
            .limit(1)
            .with_for_update(of=DataSource, skip_locked=True)
        ).scalar_one_or_none()
        if row is None:
            return None
        row.daily_tried_on = today
        return system_context(row.workspace_id), row.source_id


def read_next(db: Database, *, now: Clock = utc_now) -> bool:
    """Read one sheet that is due; False when none is."""
    if now().astimezone(INDIA).hour < FROM_HOUR:
        return False
    due = _claim(db, now)
    if due is None:
        return False
    ctx, source_id = due
    try:
        service.read_now(db, ctx, source_id, now=now)
    except AppError:  # the link was removed in the meantime
        pass
    except Exception:  # noqa: BLE001 - its text may hold what the sheet says
        log_error("daily_sheet_failed", error_kind="internal_error")
    return True
