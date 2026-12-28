"""Receipts from a connected account, added beside the bank statements and compared the same way.

A person sees a month and chooses. What they chose is read again from the account, and a receipt that
is here already is never added twice.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.connections.razorpay import razorpay
from app.connections.service import NAMES
from app.connections.zoho import zoho_books
from app.imports.receipt_rows import NEAR, Receipt, razorpay_receipt, state_of, zoho_receipt
from app.payments.csv_parse import TxnRow
from app.payments.ingest import store_rows
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import conflict, validation_failed
from app.platform.models import BankTransaction
from app.rules.dates import india_today
from app.settings import Settings

ZOHO_PAGES = 10
ALREADY = "These receipts are here already."
_MONTH = re.compile(r"(20[0-9]{2})-(0[1-9]|1[0-2])")


def _month(text: str, now: Clock) -> date:
    found = _MONTH.fullmatch(text)
    month = date(int(found[1]), int(found[2]), 1) if found else None
    if month is None or month > india_today(now()):
        raise validation_failed("month", "Choose a month up to this one.")
    return month


def _read(
    db: Database, ctx: WorkspaceContext, settings: Settings, kind: str, month: date, now: Clock
) -> tuple[list[Receipt], int, bool]:
    """The receipts of the month, how many rows could not be used, and whether that is all."""
    reader: Callable[[dict[str, Any]], Receipt | None]
    if kind == "zoho":
        with zoho_books(db, ctx, settings, now=now) as books:
            rows, more = books.rows(
                "/customerpayments", "customerpayments", ZOHO_PAGES, sort_column="date",
                sort_order="D",
            )  # fmt: skip
        prefix = f"{month:%Y-%m}"
        rows = [r for r in rows if str(r.get("date", "")).startswith(prefix)]
        reader, complete = zoho_receipt, not more
    else:
        with razorpay(db, ctx, settings, now=now) as account:
            rows, complete = account.settled(month)
        reader = razorpay_receipt
    read = [reader(r) if isinstance(r, dict) else None for r in rows]
    found = {r.external_id: r for r in read if r is not None}
    return list(found.values()), read.count(None), complete


def _here(
    session: Session, ctx: WorkspaceContext, receipts: Sequence[Receipt]
) -> tuple[set[str], list[tuple[date, Any]]]:
    """Which of them are stored, and the credits stored from about the same days."""
    if not receipts:
        return set(), []
    mine = BankTransaction.workspace_id == ctx.workspace_id
    added = session.execute(
        select(BankTransaction.external_id).where(
            mine, BankTransaction.external_id.in_([r.external_id for r in receipts])
        )
    ).scalars()
    days = [r.day for r in receipts]
    credits = session.execute(
        select(BankTransaction.txn_date, BankTransaction.amount).where(
            mine,
            BankTransaction.direction == "credit",
            BankTransaction.txn_date.between(min(days) - NEAR, max(days) + NEAR),
        )
    ).all()
    return {a for a in added if a}, [(on, amount) for on, amount in credits]


def month_of(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    month: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    receipts, unusable, complete = _read(db, ctx, settings, kind, _month(month, now), now)
    with db.begin() as session:
        added, credits = _here(session, ctx, receipts)
    return {
        "receipts": [
            {
                "receiptId": r.external_id,
                "date": r.day.isoformat(),
                "amount": f"{r.amount:.2f}",
                "direction": r.direction,
                "party": r.party,
                "reference": r.reference,
                "state": state_of(r, added, credits),
            }
            for r in receipts
        ],
        "leftOut": unusable,
        "complete": complete,
    }


@contextmanager
def refused_twice() -> Iterator[None]:
    """Two people adding the same receipt at the same moment: the database keeps the first."""
    try:
        yield
    except IntegrityError as exc:
        raise conflict("duplicate", ALREADY) from exc


def add(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    kind: str,
    month: str,
    receipt_ids: Sequence[str],
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    start, wanted = _month(month, now), set(receipt_ids)
    receipts, _, _ = _read(db, ctx, settings, kind, start, now)
    with refused_twice(), db.begin() as session:
        added, _ = _here(session, ctx, receipts)
        chosen = [r for r in receipts if r.external_id in wanted - added]
        if not chosen:
            raise conflict("duplicate", ALREADY)
        rows = [
            TxnRow(
                line_ref=str(at),
                txn_date=r.day,
                amount=r.amount,
                direction=r.direction,
                reference=r.reference[:200] or None,
                raw_row=f"{NAMES[kind]}: {r.party}, {r.reference}"[:500],
                external_id=r.external_id,
            )
            for at, r in enumerate(chosen, start=1)
        ]
        name = f"{NAMES[kind]}, {start:%B %Y}"
        which = hashlib.sha256("|".join(sorted(r.external_id for r in chosen)).encode())
        return store_rows(session, ctx, name, which.hexdigest(), rows, now=now)
