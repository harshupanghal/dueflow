"""Payment Intelligence: the bank-statement CSV parser (pure, no I/O, no AI)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.payments.csv_parse import read


def _csv(*lines: str) -> bytes:
    return "\n".join(lines).encode()


def test_debit_credit_columns_parse() -> None:
    rows = read(
        _csv(
            "Date,Narration,Debit,Credit",
            "2026-01-05,Payment from Acme INV-100,,50000.00",
            "2026-01-06,Office rent,12000.00,",
        )
    )
    assert rows is not None and len(rows) == 2
    first = rows[0]
    assert first.line_ref == "1"
    assert first.txn_date == date(2026, 1, 5)
    assert first.amount == Decimal("50000.00")
    assert first.direction == "credit"
    assert first.reference == "Payment from Acme INV-100"
    assert first.raw_row == "2026-01-05,Payment from Acme INV-100,,50000.00"
    assert rows[1].direction == "debit" and rows[1].amount == Decimal("12000.00")


def test_amount_and_type_columns_parse() -> None:
    rows = read(_csv("Date,Reference,Amount,Type", "2026-02-01,INV-200,999.50,credit"))
    assert rows is not None
    assert (rows[0].amount, rows[0].direction) == (Decimal("999.50"), "credit")


def test_reference_is_none_when_column_absent() -> None:
    rows = read(_csv("Date,Debit,Credit", "2026-01-01,,100.00"))
    assert rows is not None
    assert rows[0].reference is None


def test_blank_lines_are_skipped() -> None:
    rows = read(_csv("Date,Debit,Credit", "2026-01-01,,100.00", ",,", "2026-01-02,,50.00"))
    assert rows is not None and len(rows) == 2


def test_rejects_file_with_no_date_column() -> None:
    assert read(_csv("Debit,Credit", "100.00,")) is None


def test_rejects_file_with_no_amount_columns() -> None:
    assert read(_csv("Date,Reference", "2026-01-01,x")) is None


def test_rejects_row_with_both_debit_and_credit() -> None:
    assert read(_csv("Date,Debit,Credit", "2026-01-01,10.00,10.00")) is None


def test_rejects_row_with_neither_debit_nor_credit() -> None:
    assert read(_csv("Date,Debit,Credit", "2026-01-01,,")) is None


def test_rejects_zero_or_negative_amount() -> None:
    assert read(_csv("Date,Debit,Credit", "2026-01-01,0,")) is None
    assert read(_csv("Date,Debit,Credit", "2026-01-01,-5,")) is None


def test_rejects_unparseable_date() -> None:
    assert read(_csv("Date,Debit,Credit", "05/01/2026,,100.00")) is None


def test_rejects_duplicate_column_names() -> None:
    assert read(_csv("Date,Date,Credit", "2026-01-01,2026-01-01,100.00")) is None


def test_rejects_not_csv() -> None:
    assert read(b"\x00\x01binary") is None


def test_rejects_too_few_rows() -> None:
    assert read(_csv("Date,Debit,Credit")) is None


def test_rejects_too_many_rows() -> None:
    header = "Date,Debit,Credit"
    rows = [f"2026-01-01,{i + 1}.00," for i in range(501)]
    assert read(_csv(header, *rows)) is None


def test_amount_with_thousands_separator_parses() -> None:
    rows = read(_csv("Date,Debit,Credit", '2026-01-01,,"50,000.00"'))
    assert rows is not None and rows[0].amount == Decimal("50000.00")
