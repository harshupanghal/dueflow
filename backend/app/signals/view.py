"""The stock and capacity page: the latest imports, what they mean for orders, what is unknown."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.fulfilment.records import load_workspace
from app.inventory.imports import import_view
from app.platform.context import WorkspaceContext
from app.signals.shortages import centres_view, materials_view, unknowns_view


def signals_view(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    ws = load_workspace(session, ctx, today)
    return {
        "today": today.isoformat(),
        "stock": import_view(ws.stock.source, len(ws.stock.rows), today) if ws.stock else None,
        "work": import_view(ws.work.source, len(ws.work.rows), today) if ws.work else None,
        "materials": materials_view(ws),
        "centres": centres_view(ws),
        "unknowns": unknowns_view(ws),
    }
