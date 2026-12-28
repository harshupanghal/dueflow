"""Sales orders from Tally or a connected account, shown to a person who chooses which to add.
Nothing is saved here."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.documents import tally
from app.documents.csv_table import LineFileError
from app.documents.service import clean_name
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.errors import validation_failed
from app.platform.models import Buyer, SalesOrder
from app.procurement.line_file import MAX_ROWS, item_key

MAX_ORDERS = 200


def _problem(order: tally.TallyOrder, today: date) -> str | None:
    problems = list(order.problems)
    if order.ordered_on is not None and order.ordered_on > today:
        problems.append("Its date is in the future.")
    if len(order.lines) > MAX_ROWS:
        problems.append(f"It has more than {MAX_ROWS} items.")
    if any(len(line.item) > 60 for line in order.lines) or len(order.reference) > 60:
        problems.append("An item name or the order number is longer than 60 characters.")
    return " ".join(problems[:3]) or None


def read(
    session: Session, ctx: WorkspaceContext, filename: str, data: bytes, *, today: date
) -> dict[str, Any]:
    try:
        orders = tally.sales_orders(data)
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc
    if len(orders) > MAX_ORDERS:
        raise validation_failed(
            "file", f"The file has {len(orders)} sales orders. Export up to {MAX_ORDERS} at a time."
        )
    return {
        "fileName": clean_name(filename),
        "orders": order_drafts(session, ctx, orders, today=today),
    }


def order_drafts(
    session: Session, ctx: WorkspaceContext, orders: Sequence[tally.TallyOrder], *, today: date
) -> list[dict[str, Any]]:
    """Each order with the buyer of that name and whether it is here already."""
    buyers = {item_key(b.name): b.buyer_id for b in scoped(session, ctx, Buyer, "buyer_id").list()}
    added = {
        (o.buyer_id, item_key(o.reference))
        for o in scoped(session, ctx, SalesOrder, "sales_order_id").list(
            SalesOrder.removed_at.is_(None)
        )
    }
    items = []
    for order in orders:
        buyer_id = buyers.get(item_key(order.party))
        due = order.due_on
        if due is not None and order.ordered_on is not None and due < order.ordered_on:
            due = None  # Tally allows it; a promise before the order is no promise
        items.append(
            {
                "party": order.party,
                "buyerId": buyer_id,
                "reference": order.reference,
                "orderedOn": order.ordered_on.isoformat() if order.ordered_on else None,
                "dueOn": due.isoformat() if due else None,
                "lines": [
                    {"item": x.item, "unit": x.unit, "quantity": x.quantity} for x in order.lines
                ],
                "alreadyAdded": (buyer_id, item_key(order.reference)) in added,
                "problem": _problem(order, today),
            }
        )
    return items
