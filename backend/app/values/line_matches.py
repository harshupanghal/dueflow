"""Line matching (FR8.5): list the lines of each document and record a person's pairing.

A change bumps the case ``contentVersion``, so earlier checks and approvals become stale.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.errors import validation_failed, version_conflict
from app.platform.match_models import LineMatch
from app.platform.models import ConfirmedValue
from app.rules.fields import parse_key
from app.rules.matching import Match

_SHOWN = {
    "quantity": "quantity",
    "deliveredQuantity": "delivered",
    "unitPrice": "unit price",
    "lineTotal": "line total",
}


def _rows(session: Session, ctx: WorkspaceContext, case_id: str) -> list[LineMatch]:
    return list(
        session.execute(
            select(LineMatch)
            .where(LineMatch.workspace_id == ctx.workspace_id, LineMatch.case_id == case_id)
            .order_by(LineMatch.po_line_ref)
        ).scalars()
    )


def matches_for(session: Session, ctx: WorkspaceContext, case_id: str) -> list[Match]:
    return [
        Match(m.po_line_ref, m.invoice_line_ref, m.delivery_line_ref, m.status)
        for m in _rows(session, ctx, case_id)
    ]


def _lines(session: Session, ctx: WorkspaceContext, case_id: str) -> dict[str, dict[str, str]]:
    """``role -> lineRef -> a short description made of that line's own values``."""
    rows = session.execute(
        select(ConfirmedValue.field_key, ConfirmedValue.current_value)
        .where(ConfirmedValue.workspace_id == ctx.workspace_id, ConfirmedValue.case_id == case_id)
        .order_by(ConfirmedValue.field_key)
    )
    found: dict[str, dict[str, list[str]]] = {"po": {}, "invoice": {}, "delivery": {}}
    for key, value in rows:
        parsed = parse_key(key)
        if parsed and parsed[1] is not None and parsed[0] in found:
            if value is None:
                continue  # a blank left for a number only the other document uses is not a line
            parts = found[parsed[0]].setdefault(parsed[1], [])
            if parsed[2] in _SHOWN:
                parts.append(f"{_SHOWN[parsed[2]]} {value}")
    return {
        role: {ref: ", ".join(parts) for ref, parts in refs.items()} for role, refs in found.items()
    }


def _view(row: LineMatch) -> dict[str, Any]:
    return {
        "poLineRef": row.po_line_ref,
        "invoiceLineRef": row.invoice_line_ref,
        "deliveryLineRef": row.delivery_line_ref,
        "status": row.status,
        "origin": "manual",
        "matchVersion": row.version,
    }


def list_matches(session: Session, ctx: WorkspaceContext, case_id: str) -> dict[str, Any]:
    case_service.get_case(session, ctx, case_id)
    lines = _lines(session, ctx, case_id)
    return {
        "items": [_view(r) for r in _rows(session, ctx, case_id)],
        **{
            f"{role}Lines": [{"lineRef": r, "description": d} for r, d in refs.items()]
            for role, refs in lines.items()
        },
    }


def save_match(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    match: Match,
    match_version: int,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    lines = _lines(session, ctx, case_id)
    if match.po_line not in lines["po"]:
        raise validation_failed("poLineRef", "That PO line is not on this case.")
    if match.status == "no-match" and (match.invoice_line or match.delivery_line):
        raise validation_failed("status", "A line with no match names no other line.")
    if match.status == "confirmed" and not match.invoice_line:
        raise validation_failed("invoiceLineRef", "Choose the invoice line.")
    rows = _rows(session, ctx, case_id)
    others = [r for r in rows if r.po_line_ref != match.po_line]
    for field, role, ref, used in (
        ("invoiceLineRef", "invoice", match.invoice_line, {r.invoice_line_ref for r in others}),
        (
            "deliveryLineRef",
            "delivery",
            match.delivery_line,
            {r.delivery_line_ref for r in others},
        ),
    ):
        if ref and ref not in lines[role]:
            raise validation_failed(field, "That line is not on this case.")
        if ref and ref in used:
            raise validation_failed(field, "That line is already matched to another PO line.")
    row = next((r for r in rows if r.po_line_ref == match.po_line), None)
    if (row.version if row else 0) != match_version:
        raise version_conflict(row.version if row else 0, _view(row) if row else {})
    if row is None:
        row = LineMatch(
            match_id=new_id(),
            workspace_id=ctx.workspace_id,
            case_id=case_id,
            po_line_ref=match.po_line,
            version=0,
        )
        session.add(row)
    row.invoice_line_ref, row.delivery_line_ref = match.invoice_line, match.delivery_line
    row.status, row.decided_by, row.decided_at = match.status, ctx.user_id or "", now()
    row.version += 1
    session.flush()
    case_service.bump_content_version(session, ctx, case_id, now=now)
    record(session, ctx, "line-matched", case_id=case_id, ref=("line_match", row.match_id), now=now)
    case_service.add_timeline(
        session, ctx, case, "value-confirmed", f"Line {match.po_line} matching saved", now=now
    )
    return _view(row)
