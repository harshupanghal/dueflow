"""Value review: list values with their source, confirm, correct or enter (BR4.1 to BR4.5, FR7.2).

Every change runs under the case row lock, checks ``valueVersion``, writes a ``ValueChange`` row,
bumps the case ``contentVersion`` (which makes earlier checks stale) and, when every quantity is now
confirmed and every line has its partner, moves the case from Values review to Ready for checks.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.errors import AppError, not_found, validation_failed, version_conflict
from app.platform.models import ConfirmedValue, ExtractedValue, ValueChange
from app.rules import matching
from app.values import line_matches, readiness

ACTIONS = ("confirm", "correct", "enter")
_AUDIT = {"confirm": "value-confirmed", "correct": "value-corrected", "enter": "value-entered"}
_TIMELINE = {"confirm": "value-confirmed", "correct": "value-confirmed", "enter": "value-confirmed"}


def _source(session: Session, extracted: ExtractedValue | None) -> dict[str, Any] | None:
    if extracted is None or extracted.status != "proposed":
        return None
    source: dict[str, Any] = {
        "documentId": extracted.source_document_id,
        "page": extracted.page,
        "quotedText": extracted.quoted_text,
    }
    if extracted.location is not None:  # C1: location is a string when present, never null
        source["location"] = extracted.location
    return source


def value_view(session: Session, row: ConfirmedValue) -> dict[str, Any]:
    extracted = (
        session.get(ExtractedValue, row.extracted_value_id) if row.extracted_value_id else None
    )
    view: dict[str, Any] = {
        "fieldKey": row.field_key,
        "proposedValue": extracted.raw_value if extracted else None,
        "currentValue": row.current_value,
        "originalValue": row.original_value,
        "status": row.status,
        "moneyAffecting": row.money_affecting,
        "currency": row.currency,
        "confidence": float(extracted.confidence)
        if extracted and extracted.confidence is not None
        else None,
        "valueVersion": row.version,
    }
    source = _source(session, extracted)
    if source is not None:
        view["source"] = source
    return view


def _rows(
    session: Session, ctx: WorkspaceContext, case_id: str, *, for_update: bool = False
) -> list[ConfirmedValue]:
    stmt = (
        select(ConfirmedValue)
        .where(ConfirmedValue.workspace_id == ctx.workspace_id, ConfirmedValue.case_id == case_id)
        .order_by(ConfirmedValue.field_key)
    )
    if for_update:
        stmt = stmt.with_for_update()
    return list(session.execute(stmt).scalars())


def list_values(session: Session, ctx: WorkspaceContext, case_id: str) -> dict[str, Any]:
    case_service.get_case(session, ctx, case_id)
    rows = _rows(session, ctx, case_id)
    # Blanks that a line match made meaningless are kept in storage but not asked for.
    retired = matching.apply(
        {r.field_key: r.current_value for r in rows},
        line_matches.matches_for(session, ctx, case_id),
    ).dropped
    return {
        "schemaVersion": "1",
        "items": [value_view(session, r) for r in rows if r.field_key not in retired],
    }


def _conflict(session: Session, row: ConfirmedValue) -> AppError:
    return version_conflict(row.version, value_view(session, row))


def put_value(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    field_key: str,
    action: str,
    value: str | None,
    value_version: int,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    """Apply one confirm, correct or enter; returns the saved value."""
    if action not in ACTIONS:
        raise validation_failed("action", "Choose confirm, correct or enter.")
    if not readiness.is_known(field_key):
        raise not_found("The field")
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    row = session.execute(
        select(ConfirmedValue)
        .where(ConfirmedValue.case_id == case_id, ConfirmedValue.field_key == field_key)
        .with_for_update()
    ).scalar_one_or_none()
    if (
        row is not None and row.workspace_id != ctx.workspace_id
    ):  # pragma: no cover - case lookup already scoped
        raise not_found("The field")

    previous: str | None
    if action == "confirm":
        if row is None:
            raise not_found("The value")
        if row.status in readiness.CONFIRMED_STATUSES:
            return value_view(
                session, row
            )  # confirming again is a no-op, whatever version was sent
        if row.version != value_version:
            raise _conflict(session, row)
        if row.status == "unresolved" or row.current_value is None:
            raise validation_failed("value", "There is no value to confirm. Enter one.")
        new_value, new_status, previous = row.current_value, "confirmed", row.current_value
    else:
        if value is None:
            raise validation_failed("value", "Enter a value.")
        new_value = readiness.validate_value_text(field_key, value)
        if action == "enter":
            if row is not None and row.status != "unresolved":
                raise validation_failed(
                    "action", "A value is already there. Use correct to change it."
                )
            if row is None and value_version != 0:
                raise validation_failed("valueVersion", "A new value starts at version 0.")
        elif row is None:
            raise not_found("The value")
        if row is not None and row.version != value_version:
            raise _conflict(session, row)
        new_status = "corrected"
        previous = row.current_value if row is not None else None

    if action == "enter" and case.state == "documents-ready":
        case_service.request_transition(
            session, ctx, case_id, "start-values-review", case.version, now=now
        )
    if row is None:
        row = ConfirmedValue(
            confirmed_value_id=new_id(), workspace_id=ctx.workspace_id, case_id=case_id, field_key=field_key,
            extracted_value_id=None, money_affecting=readiness.is_money_affecting(field_key), currency=None,
            original_value=None, current_value=None, status="unresolved", version=0,
        )  # fmt: skip
        session.add(row)
    row.current_value, row.status = new_value, new_status
    row.confirmed_by, row.confirmed_at = ctx.user_id, now()
    row.version += 1
    session.flush()
    session.add(
        ValueChange(
            change_id=new_id(),
            confirmed_value_id=row.confirmed_value_id,
            workspace_id=ctx.workspace_id,
            action=action,
            previous_value=previous,
            new_value=new_value,
            actor_id=ctx.user_id or "",
            occurred_at=now(),
        )  # fmt: skip
    )
    case_service.bump_content_version(session, ctx, case_id, now=now)
    record(
        session,
        ctx,
        _AUDIT[action],
        case_id=case_id,
        ref=("confirmed_value", row.confirmed_value_id),
        now=now,
    )
    case_service.add_timeline(
        session, ctx, case, _TIMELINE[action], f"{field_key} {action}", now=now
    )
    advance_when_ready(session, ctx, case_id, now)
    return value_view(session, row)


def advance_when_ready(session: Session, ctx: WorkspaceContext, case_id: str, now: Clock) -> None:
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    if case.state != "values-review":
        return
    states = [
        readiness.ValueState(r.field_key, r.money_affecting, r.status)
        for r in _rows(session, ctx, case_id)
    ]
    matches = line_matches.matches_for(session, ctx, case_id)
    if readiness.assess(states, matches).ready:
        case_service.request_transition(
            session, ctx, case_id, "mark-ready-for-checks", case.version, now=now
        )
