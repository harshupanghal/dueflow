"""Read the workspace audit log (FR12.3): newest first, filtered, paged.

The entries hold ids; the names beside them are looked up while reading (``subjects.py``).
"""

from __future__ import annotations

import base64
from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.audit import areas, subjects
from app.platform.context import WorkspaceContext
from app.platform.errors import validation_failed
from app.platform.models import AuditEntry

PAGE_SIZE = 50


def _encode(entry: AuditEntry) -> str:
    raw = f"{entry.occurred_at.isoformat()}|{entry.audit_entry_id}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode(cursor: str) -> tuple[datetime, str]:
    try:
        stamp, entry_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|", 1)
        return datetime.fromisoformat(stamp), entry_id
    except (ValueError, UnicodeDecodeError) as exc:
        raise validation_failed("cursor", "The page cursor is not valid.") from exc


def _subject(found: subjects.Subject | None) -> dict[str, str] | None:
    if found is None:
        return None
    return {"name": found.name, "kind": found.kind, "id": found.record_id}


def read_page(
    session: Session,
    ctx: WorkspaceContext,
    *,
    actor_id: str | None = None,
    case_id: str | None = None,
    action: str | None = None,
    area: str | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    when, ident = AuditEntry.occurred_at, AuditEntry.audit_entry_id
    conditions: list[Any] = [AuditEntry.workspace_id == ctx.workspace_id]
    for column, wanted in (
        (AuditEntry.actor_id, actor_id),
        (AuditEntry.case_id, case_id),
        (AuditEntry.action, action),
    ):
        if wanted:
            conditions.append(column == wanted)
    if area:
        conditions.append(AuditEntry.action.in_(areas.actions_in(area)))
    if cursor:
        stamp, last_id = _decode(cursor)
        conditions.append(or_(when < stamp, and_(when == stamp, ident < last_id)))
    rows = list(
        session.execute(
            select(AuditEntry)
            .where(*conditions)
            .order_by(when.desc(), ident.desc())
            .limit(PAGE_SIZE + 1)
        ).scalars()
    )
    page = rows[:PAGE_SIZE]
    about = subjects.subjects(session, ctx, page)
    names = subjects.people(session, ctx)
    return {
        "items": [
            {
                "time": e.occurred_at.isoformat(),
                "actorId": e.actor_id or "",
                "action": e.action,
                "caseId": e.case_id or "",
                "outcome": e.outcome,
                "actorName": names.get(e.actor_id or ""),
                "area": areas.AREA_OF.get(e.action),
                "subject": _subject(about.get(e.audit_entry_id)),
            }
            for e in page
        ],
        "nextCursor": _encode(page[-1]) if len(rows) > PAGE_SIZE else None,
        "people": [{"userId": key, "name": name} for key, name in names.items()],
    }
