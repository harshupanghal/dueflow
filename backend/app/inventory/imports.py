"""Import a stock count or a work list, set a work centre's hours, and read the latest of each.

Everything is uploaded or typed by a person, or read from a sheet a person linked (``app/sources``).
The last import counts, whatever its date, so a wrong file is corrected by importing the right one.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.documents.csv_table import LineFileError
from app.documents.service import clean_name
from app.inventory.capacity import Hours
from app.inventory.line_files import read_stock, read_work
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import validation_failed
from app.platform.models import StockList, StockRow, WorkCentre, WorkList, WorkRow
from app.procurement.line_file import item_key
from app.procurement.purchases import clean_text
from app.rules.dates import india_today, parse_date
from app.rules.quantity import QuantityError, parse_quantity


@dataclass(frozen=True)
class Stock:
    source: StockList
    rows: list[StockRow]

    @property
    def quantities(self) -> dict[tuple[str, str | None], Decimal]:
        """By item key and unit; an item counted in several places adds up."""
        totals: dict[tuple[str, str | None], Decimal] = defaultdict(Decimal)
        for row in self.rows:
            totals[item_key(row.code), row.unit] += row.quantity
        return dict(totals)


@dataclass(frozen=True)
class WorkToDo:
    source: WorkList
    rows: list[WorkRow]


def _read[T](reader: Callable[[bytes], Sequence[T]], data: bytes) -> Sequence[T]:
    try:
        return reader(data)
    except LineFileError as exc:
        raise validation_failed("file", str(exc)) from exc


def _save(
    session: Session,
    ctx: WorkspaceContext,
    kind: type[StockList] | type[WorkList],
    *,
    filename: str,
    as_of: str,
    rows: Callable[[str], Iterable[Any]],
    action: str,
    now: Clock,
    on_behalf_of: str | None = None,
) -> str:
    day = parse_date(as_of, india_today(now()))
    if day is None:
        raise validation_failed("asOf", "Enter a date up to today.")
    source = kind(
        list_id=new_id(),
        workspace_id=ctx.workspace_id,
        as_of=day,
        original_name=clean_name(filename),
        added_by=ctx.user_id or on_behalf_of or "",
        added_at=now(),
    )
    session.add(source)
    session.flush()
    session.add_all(rows(source.list_id))
    session.flush()
    record(session, ctx, action, ref=(kind.__tablename__, source.list_id), now=now)
    return source.list_id


def import_stock(
    session: Session,
    ctx: WorkspaceContext,
    *,
    filename: str,
    data: bytes,
    as_of: str,
    now: Clock = utc_now,
    on_behalf_of: str | None = None,
) -> str:
    lines = _read(read_stock, data)

    def rows(list_id: str) -> Iterable[StockRow]:
        return (
            StockRow(
                list_id=list_id,
                file_row=line.row,
                workspace_id=ctx.workspace_id,
                code=line.code,
                description=line.description,
                unit=line.unit,
                location=line.location,
                quantity=line.quantity,
            )
            for line in lines
        )

    return _save(session, ctx, StockList, filename=filename, as_of=as_of, rows=rows,
          action="stock-imported", now=now, on_behalf_of=on_behalf_of)  # fmt: skip


def import_work(
    session: Session,
    ctx: WorkspaceContext,
    *,
    filename: str,
    data: bytes,
    as_of: str,
    now: Clock = utc_now,
    on_behalf_of: str | None = None,
) -> str:
    lines = _read(read_work, data)

    def rows(list_id: str) -> Iterable[WorkRow]:
        return (
            WorkRow(
                list_id=list_id,
                file_row=line.row,
                workspace_id=ctx.workspace_id,
                order_reference=line.order_reference,
                buyer=line.buyer,
                centre=line.centre,
                hours=line.hours,
            )
            for line in lines
        )

    return _save(session, ctx, WorkList, filename=filename, as_of=as_of, rows=rows,
          action="work-imported", now=now, on_behalf_of=on_behalf_of)  # fmt: skip


def set_hours(
    session: Session,
    ctx: WorkspaceContext,
    *,
    centre: str,
    hours_per_day: str | None,
    days_per_week: int,
    now: Clock = utc_now,
) -> None:
    """Say how much a work centre works; no hours takes the statement back."""
    key = item_key(clean_text(centre, "centre", 60))
    row = session.get(WorkCentre, (ctx.workspace_id, key), with_for_update=True)
    if not hours_per_day:
        if row is not None:
            session.delete(row)
    else:
        try:
            hours = parse_quantity(hours_per_day.strip()).value
        except QuantityError:
            hours = Decimal(0)
        if not 0 < hours <= 10_000:
            raise validation_failed("hoursPerDay", "Enter the hours in digits, like 16 or 7.5.")
        if row is None:
            row = WorkCentre(workspace_id=ctx.workspace_id, centre_key=key)
            session.add(row)
        row.hours_per_day = hours
        row.days_per_week = days_per_week
        row.set_by = ctx.user_id or ""
        row.set_at = now()
    session.flush()
    record(session, ctx, "work-hours-set", ref=("workspace", ctx.workspace_id), now=now)


def latest_stock(session: Session, ctx: WorkspaceContext) -> Stock | None:
    found = scoped(session, ctx, StockList, "list_id").list(
        order_by=(StockList.added_at.desc(), StockList.list_id), limit=1
    )
    if not found:
        return None
    rows = scoped(session, ctx, StockRow, "list_id").list(
        StockRow.list_id == found[0].list_id, order_by=StockRow.file_row
    )
    return Stock(found[0], rows)


def latest_work(session: Session, ctx: WorkspaceContext) -> WorkToDo | None:
    found = scoped(session, ctx, WorkList, "list_id").list(
        order_by=(WorkList.added_at.desc(), WorkList.list_id), limit=1
    )
    if not found:
        return None
    rows = scoped(session, ctx, WorkRow, "list_id").list(
        WorkRow.list_id == found[0].list_id, order_by=WorkRow.file_row
    )
    return WorkToDo(found[0], rows)


def stated_hours(session: Session, ctx: WorkspaceContext) -> dict[str, Hours]:
    rows = scoped(session, ctx, WorkCentre, "centre_key").list()
    return {r.centre_key: Hours(r.hours_per_day, r.days_per_week) for r in rows}


def import_view(source: StockList | WorkList, rows: int, today: date) -> dict[str, Any]:
    return {
        "asOf": source.as_of.isoformat(),
        "ageDays": (today - source.as_of).days,
        "fileName": source.original_name,
        "rowCount": rows,
    }
