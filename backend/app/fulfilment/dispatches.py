"""Record what was sent to the buyer and when it arrived: the evidence behind "delivered".

A dispatch without a recorded delivery is dispatched, never assumed delivered.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.fulfilment.orders import live_order, past_date
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import not_found
from app.platform.models import OrderDispatch, OrderDispatchLine, SalesOrderLine
from app.procurement.purchases import clean_text
from app.procurement.quantities import typed_quantities


def _optional(text: str | None) -> str | None:
    return clean_text(text, "reference", 60) if text and text.strip() else None


def record_dispatch(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    *,
    dispatched_on: str,
    reference: str | None,
    quantities: Sequence[tuple[str, str]],
    now: Clock = utc_now,
) -> None:
    order = live_order(session, ctx, sales_order_id)
    day = past_date(dispatched_on, "dispatchedOn", now, order.ordered_on)
    order_lines = scoped(session, ctx, SalesOrderLine, "line_id").list(
        SalesOrderLine.sales_order_id == sales_order_id
    )
    sent = typed_quantities({line.code: line.line_id for line in order_lines}, quantities)
    dispatch_id = new_id()
    session.add(
        OrderDispatch(
            dispatch_id=dispatch_id,
            workspace_id=ctx.workspace_id,
            sales_order_id=sales_order_id,
            dispatched_on=day,
            reference=_optional(reference),
            added_by=ctx.user_id or "",
            added_at=now(),
        )
    )
    session.flush()
    session.add_all(
        OrderDispatchLine(
            dispatch_id=dispatch_id,
            line_id=line_id,
            workspace_id=ctx.workspace_id,
            quantity=quantity,
        )
        for line_id, quantity in sent.values()
    )
    session.flush()
    record(session, ctx, "dispatch-recorded", ref=("order_dispatch", dispatch_id), now=now)


def _live_dispatch(
    session: Session, ctx: WorkspaceContext, sales_order_id: str, dispatch_id: str
) -> OrderDispatch:
    live_order(session, ctx, sales_order_id)
    dispatch = scoped(session, ctx, OrderDispatch, "dispatch_id").get(dispatch_id, for_update=True)
    if (
        dispatch is None
        or dispatch.sales_order_id != sales_order_id
        or dispatch.removed_at is not None
    ):
        raise not_found("The dispatch")
    return dispatch


def record_delivery(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    dispatch_id: str,
    *,
    delivered_on: str | None,
    reference: str | None,
    now: Clock = utc_now,
) -> None:
    """Set when a dispatch reached the buyer and the proof seen; no date takes it back."""
    dispatch = _live_dispatch(session, ctx, sales_order_id, dispatch_id)
    if delivered_on:
        dispatch.delivered_on = past_date(delivered_on, "deliveredOn", now, dispatch.dispatched_on)
        dispatch.proof_reference = _optional(reference)
    else:
        dispatch.delivered_on = dispatch.proof_reference = None
    session.flush()
    record(session, ctx, "dispatch-delivered", ref=("order_dispatch", dispatch_id), now=now)


def remove_dispatch(
    session: Session,
    ctx: WorkspaceContext,
    sales_order_id: str,
    dispatch_id: str,
    *,
    now: Clock = utc_now,
) -> None:
    dispatch = _live_dispatch(session, ctx, sales_order_id, dispatch_id)
    dispatch.removed_by = ctx.user_id
    dispatch.removed_at = now()
    session.flush()
    record(session, ctx, "dispatch-removed", ref=("order_dispatch", dispatch_id), now=now)
