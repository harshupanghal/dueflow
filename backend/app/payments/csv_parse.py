"""A bank statement from a CSV file: fixed code, no AI, no I/O.

The first row names the columns. A date column and either an ``amount``+``type`` pair or a
``debit``/``credit`` pair are required; a reference/narration column is read when present. Each
row is kept as the quoted source of the values read from it (same idea as
``app.documents.csv_lines``, a different schema).
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

MIME_TYPE = "text/csv"
MAX_ROWS = 500
_COLUMNS = {
    "date": ("date", "txndate", "transactiondate", "valuedate"),
    "debit": ("debit", "withdrawal", "debitamount"),
    "credit": ("credit", "deposit", "creditamount"),
    "amount": ("amount",),
    "type": ("type", "drcr", "crdr"),
    "reference": ("reference", "narration", "description", "particulars"),
}


@dataclass(frozen=True)
class TxnRow:
    line_ref: str
    txn_date: date
    amount: Decimal
    direction: str  # credit | debit
    reference: str | None
    raw_row: str


def _column(title: str) -> str | None:
    plain = "".join(ch for ch in title.lower() if ch.isalnum())
    return next((name for name, titles in _COLUMNS.items() if plain in titles), None)


def _amount(text: str) -> Decimal | None:
    try:
        value = Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None
    return value if value > 0 else None


def _row_amount(record: dict[str, str]) -> tuple[Decimal, str] | None:
    """The (amount, direction) a row states, from whichever columns are present."""
    debit, credit = record.get("debit", ""), record.get("credit", "")
    if debit or credit:
        if bool(debit) == bool(credit):  # both or neither filled: not a valid row
            return None
        value = _amount(debit or credit)
        return (value, "debit" if debit else "credit") if value is not None else None
    amount, kind = record.get("amount", ""), record.get("type", "").strip().lower()
    if not amount or kind not in ("credit", "debit"):
        return None
    value = _amount(amount)
    return (value, kind) if value is not None else None


def read(data: bytes) -> list[TxnRow] | None:
    """The transactions of a bank statement, or ``None`` when ``data`` is not one."""
    try:
        text = data.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text), strict=True))
    except (UnicodeDecodeError, csv.Error):
        return None
    if "\0" in text or len(rows) < 2 or len(rows) > MAX_ROWS + 1:
        return None
    columns = [_column(title) for title in rows[0]]
    named = [c for c in columns if c]
    has_amount = ("debit" in named or "credit" in named) or ("amount" in named and "type" in named)
    if "date" not in named or not has_amount or len(named) != len(set(named)):
        return None
    txns: list[TxnRow] = []
    for index, row in enumerate(rows[1:], start=1):
        if not any(field.strip() for field in row):
            continue
        record = {name: field.strip() for name, field in zip(columns, row, strict=False) if name}
        parsed = _row_amount(record)
        if parsed is None:
            return None
        try:
            txn_date = date.fromisoformat(record.get("date", ""))
        except ValueError:
            return None
        amount, direction = parsed
        quoted = ",".join(row)[:500]
        reference = record.get("reference") or None
        txns.append(TxnRow(str(index), txn_date, amount, direction, reference, quoted))
    return txns or None
