"""What matching knows about each case: its invoice number, confirmed total and invoice date."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.payments import reconcile
from app.platform.context import WorkspaceContext
from app.platform.models import Case, ConfirmedValue
from app.values.readiness import CONFIRMED_STATUSES


def invoice_totals_and_dates(
    session: Session, ctx: WorkspaceContext, case_ids: list[str]
) -> tuple[dict[str, Decimal], dict[str, date]]:
    """Totals only once a person confirmed them; a total AI read is no amount owed yet."""
    if not case_ids:
        return {}, {}
    confirmed = session.execute(
        select(ConfirmedValue).where(
            ConfirmedValue.workspace_id == ctx.workspace_id,
            ConfirmedValue.case_id.in_(case_ids),
            ConfirmedValue.field_key.in_(("invoice.invoiceTotal", "invoice.invoiceDate")),
        )
    ).scalars()
    totals: dict[str, Decimal] = {}
    dates: dict[str, date] = {}
    for v in confirmed:
        if not v.current_value:
            continue
        if v.field_key == "invoice.invoiceTotal":
            if v.status not in CONFIRMED_STATUSES:
                continue
            try:
                totals[v.case_id] = Decimal(v.current_value)
            except InvalidOperation:
                continue
        else:
            try:
                dates[v.case_id] = date.fromisoformat(v.current_value)
            except ValueError:
                continue
    return totals, dates


def match_candidates(session: Session, ctx: WorkspaceContext) -> list[reconcile.CaseCandidate]:
    cases = list(
        session.execute(
            select(Case).where(
                Case.workspace_id == ctx.workspace_id, Case.deletion_status == "none"
            )
        ).scalars()
    )
    if not cases:
        return []
    totals, dates = invoice_totals_and_dates(session, ctx, [c.case_id for c in cases])
    return [
        reconcile.CaseCandidate(
            case_id=c.case_id,
            case_number=c.case_number,
            invoice_number=c.invoice_number,
            invoice_total=totals.get(c.case_id),
            invoice_date=dates.get(c.case_id),
        )
        for c in cases
    ]
