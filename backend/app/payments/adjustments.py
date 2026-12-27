"""Record or remove a credit note, TDS or buyer deduction on a case (roadmap phase 1).

A person types it; nothing here is read by AI or worked out. It changes what the case is owed
(``case_status``), never the invoice values, the checks or the case state, and nothing is sent, so
it is allowed in any state (deductions usually surface after the message, or after closing). The
case row is locked first, so two people cannot together adjust away more than the invoice.
A removed adjustment is kept with who removed it and when; the case history shows both steps.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.payments.adjustment_rules import KIND_LABELS, exceeds_total
from app.payments.invoice_values import invoice_totals_and_dates
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, not_found, validation_failed
from app.platform.models import Case, CaseAdjustment
from app.rules.dates import india_today, parse_date
from app.rules.money import parse_amount

REFERENCE_MAX = 100
NOTE_MAX = 500


def active_adjustments(
    session: Session, ctx: WorkspaceContext, case_id: str
) -> list[CaseAdjustment]:
    return scoped(session, ctx, CaseAdjustment, "adjustment_id").list(
        CaseAdjustment.case_id == case_id,
        CaseAdjustment.removed_at.is_(None),
        order_by=(CaseAdjustment.adjusted_on, CaseAdjustment.recorded_at),
    )


def _text(field: str, value: str | None, limit: int) -> str | None:
    cleaned = (value or "").strip()
    if len(cleaned) > limit:
        raise validation_failed(field, f"Keep the {field} to {limit} characters.")
    return cleaned or None


def _log(
    session: Session, ctx: WorkspaceContext, case: Case, row: CaseAdjustment, verb: str, now: Clock
) -> None:
    record(
        session, ctx, f"adjustment-{verb}", case_id=case.case_id,
        ref=("adjustment", row.adjustment_id), now=now,
    )  # fmt: skip
    case_service.add_timeline(
        session, ctx, case, "adjustment",
        f"{KIND_LABELS[row.kind]} {verb}: {row.amount:.2f}", now=now,
    )  # fmt: skip
    session.flush()


def record_adjustment(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    *,
    kind: str,
    amount: str,
    adjusted_on: str,
    reference: str | None,
    note: str | None,
    now: Clock = utc_now,
) -> None:
    if kind not in KIND_LABELS:
        raise validation_failed("kind", "Choose a credit note, TDS or buyer deduction.")
    value = parse_amount(amount)
    if value is None:
        raise validation_failed("amount", "Enter the amount in digits, for example 1180.50.")
    day = parse_date(adjusted_on, india_today(now()))
    if day is None:
        raise validation_failed("date", "Enter a date that is not in the future.")
    ref_text = _text("reference", reference, REFERENCE_MAX)
    note_text = _text("note", note, NOTE_MAX)

    case = case_service.get_case(session, ctx, case_id, for_update=True)
    existing = active_adjustments(session, ctx, case_id)
    if any(
        (a.kind, a.amount, a.adjusted_on, a.reference) == (kind, value, day, ref_text)
        for a in existing
    ):
        raise conflict("duplicate", "The same entry is already recorded on this case.")
    totals, _ = invoice_totals_and_dates(session, ctx, [case_id])
    if exceeds_total([a.amount for a in existing], value, totals.get(case_id)):
        raise validation_failed(
            "amount", "Credit notes and deductions cannot add up to more than the invoice total."
        )
    row = CaseAdjustment(
        adjustment_id=new_id(),
        workspace_id=ctx.workspace_id,
        case_id=case_id,
        kind=kind,
        amount=value,
        adjusted_on=day,
        reference=ref_text,
        note=note_text,
        recorded_by=ctx.user_id or "",
        recorded_at=now(),
    )
    session.add(row)
    _log(session, ctx, case, row, "recorded", now)


def remove_adjustment(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    adjustment_id: str,
    *,
    now: Clock = utc_now,
) -> None:
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    row = scoped(session, ctx, CaseAdjustment, "adjustment_id").get(adjustment_id, for_update=True)
    if row is None or row.case_id != case_id or row.removed_at is not None:
        raise not_found("The credit note or deduction")
    row.removed_by = ctx.user_id
    row.removed_at = now()
    _log(session, ctx, case, row, "removed", now)
