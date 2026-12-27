"""Everything an answer is taken from, read once per question in the workspace of the person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.ask.understand import Names
from app.fulfilment.records import Workspace, load_workspace
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import Buyer
from app.procurement.line_file import item_key


@dataclass(frozen=True)
class Facts:
    session: Session
    ctx: WorkspaceContext
    today: date
    workspace: Workspace
    names: Names


def load_facts(session: Session, ctx: WorkspaceContext, today: date) -> Facts:
    workspace = load_workspace(session, ctx, today)
    buyers = scoped(session, ctx, Buyer, "buyer_id").list(order_by=(Buyer.name, Buyer.buyer_id))
    items: dict[str, str] = {}
    lines = [line for placed in workspace.placed.values() for line in placed.lines]
    for code in [r.code for r in (workspace.stock.rows if workspace.stock else [])] + [
        line.code for line in lines
    ]:
        items.setdefault(item_key(code), code)
    names = {
        "buyer": {b.buyer_id: b.name for b in buyers},
        "item": items,
        "order": {o.id: o.order.reference for o in workspace.orders},
    }
    return Facts(session, ctx, today, workspace, names)
