"""Stored quotation and order lines, and how their figures are written in a response."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import ProcurementLine
from app.procurement.line_file import PricedLine


def plain(value: Decimal | None) -> str | None:
    """Plain digits without trailing zeros: 250.500 is shown as 250.5."""
    return format(value.normalize(), "f") if value is not None else None


def money(value: Decimal | None) -> str | None:
    """At least 2 decimals; a unit price keeps up to the 4 it was quoted with."""
    if value is None:
        return None
    return f"{value:.2f}" if value == round(value, 2) else plain(value)


def _priced(row: ProcurementLine) -> PricedLine:
    return PricedLine(
        code=row.code,
        description=row.description,
        unit=row.unit,
        quantity=row.quantity,
        unit_price=row.unit_price,
        tax_rate=row.tax_rate,
        row=row.file_row,
        raw_row=row.raw_row,
    )


def lines_by_owner(
    session: Session, ctx: WorkspaceContext, quotation_ids: list[str], order_ids: list[str]
) -> dict[str, list[PricedLine]]:
    rows = scoped(session, ctx, ProcurementLine, "line_id").list(
        ProcurementLine.quotation_id.in_(quotation_ids) | ProcurementLine.order_id.in_(order_ids),
        order_by=ProcurementLine.file_row,
    )
    found: dict[str, list[PricedLine]] = defaultdict(list)
    for row in rows:
        found[row.quotation_id or row.order_id or ""].append(_priced(row))
    return found
