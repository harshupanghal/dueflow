"""Payment Intelligence: ingest_statement / list_statements / get_statement (real database)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import text

from app.payments import service
from app.platform.context import new_id
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import ConfirmedValue
from tests.u1.factories import ctx_for, make_buyer, make_case, make_user, make_workspace

pytestmark = pytest.mark.db

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)


def _csv(*lines: str) -> bytes:
    return "\n".join(lines).encode()


def _env(migrated_db: Database) -> tuple[Database, object]:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
        ws = make_workspace(s)
        user = make_user(s, ws)
        buyer = make_buyer(s, ws)
        case = make_case(s, ws, buyer, user, number="C-000100", invoice_number="INV-500")
        for key, value in (
            ("invoice.invoiceTotal", "500.00"),
            ("invoice.invoiceDate", "2026-01-01"),
        ):
            s.add(
                ConfirmedValue(
                    confirmed_value_id=new_id(),
                    workspace_id=ws.workspace_id,
                    case_id=case.case_id,
                    field_key=key,
                    money_affecting=True,
                    original_value=value,
                    current_value=value,
                    status="confirmed",
                    version=1,
                    confirmed_by=user.user_id,
                    confirmed_at=NOW,
                )
            )
        ctx = ctx_for(ws, user)
    return migrated_db, ctx


def test_ingest_matches_a_credit_and_skips_a_debit(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv(
        "Date,Narration,Debit,Credit",
        "2026-01-05,Payment for INV-500,,500.00",
        "2026-01-06,Office rent,1200.00,",
    )
    result = service.ingest_statement(db, ctx, "statement.csv", data, now=lambda: NOW)
    assert result["rowCount"] == 2
    assert result["counts"] == {
        "matched": 1,
        "amount-mismatch": 0,
        "unmatched": 1,
        "ambiguous": 0,
        "split": 0,
    }


def test_duplicate_upload_is_refused(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv("Date,Debit,Credit", "2026-01-05,,500.00")
    service.ingest_statement(db, ctx, "statement.csv", data, now=lambda: NOW)
    with pytest.raises(AppError) as exc:
        service.ingest_statement(db, ctx, "statement.csv", data, now=lambda: NOW)
    assert exc.value.code == "conflict"


def test_unrecognized_file_is_refused(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    with pytest.raises(AppError) as exc:
        service.ingest_statement(db, ctx, "notes.txt", b"hello", now=lambda: NOW)
    assert exc.value.code == "validation_failed"


def test_list_and_get_statement(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv(
        "Date,Narration,Debit,Credit",
        "2026-01-05,Payment for INV-500,,500.00",
        "2026-01-06,Office rent,1200.00,",
    )
    uploaded = service.ingest_statement(db, ctx, "statement.csv", data, now=lambda: NOW)
    with db.begin() as s:
        listed = service.list_statements(s, ctx)
        assert len(listed) == 1
        assert listed[0]["counts"]["matched"] == 1
        detail = service.get_statement(s, ctx, uploaded["statementId"])
    assert detail["rowCount"] == 2
    assert len(detail["transactions"]) == 2
    matched = next(t for t in detail["transactions"] if t["match"]["status"] == "matched")
    assert matched["match"]["caseId"] is not None
    unmatched = next(t for t in detail["transactions"] if t["direction"] == "debit")
    assert unmatched["match"]["status"] == "unmatched" and unmatched["match"]["caseId"] is None


def test_get_statement_from_another_workspace_is_not_found(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv("Date,Debit,Credit", "2026-01-05,,500.00")
    uploaded = service.ingest_statement(db, ctx, "statement.csv", data, now=lambda: NOW)
    with db.begin() as s:
        other_ws = make_workspace(s, "Other")
        other_user = make_user(s, other_ws)
        other_ctx = ctx_for(other_ws, other_user)
    with db.begin() as s, pytest.raises(AppError) as exc:
        service.get_statement(s, other_ctx, uploaded["statementId"])
    assert exc.value.code == "not_found"


def _unmatched_transaction_id(db: Database, ctx: object) -> tuple[str, str]:
    """A credit transaction that finds no candidate at ingestion (no reference, wrong amount)."""
    data = _csv("Date,Narration,Debit,Credit", "2026-02-01,Unreferenced payment,,10.00")
    uploaded = service.ingest_statement(db, ctx, "unref.csv", data, now=lambda: NOW)
    with db.begin() as s:
        detail = service.get_statement(s, ctx, uploaded["statementId"])
    return detail["transactions"][0]["transactionId"], uploaded["statementId"]


def test_resolve_assigns_a_case_and_computes_amount_mismatch(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    transaction_id, _ = _unmatched_transaction_id(db, ctx)
    with db.begin() as s:
        case_id = s.execute(text('select case_id from "case"')).scalar_one()
    later = datetime(2026, 12, 21, 10, 0, tzinfo=UTC)
    view = service.resolve_match(db, ctx, transaction_id, case_id, now=lambda: later)
    assert view["match"]["status"] == "amount-mismatch"  # 10.00 != the case's confirmed 500.00
    assert view["match"]["caseId"] == case_id
    assert view["match"]["resolvedBy"] == ctx.user_id  # type: ignore[attr-defined]
    assert view["match"]["resolvedAt"] == later.isoformat()


def test_resolve_to_the_right_amount_computes_matched(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv("Date,Narration,Debit,Credit", "2026-04-01,Unreferenced,,500.00")
    uploaded = service.ingest_statement(db, ctx, "unref.csv", data, now=lambda: NOW)
    with db.begin() as s:
        detail = service.get_statement(s, ctx, uploaded["statementId"])
        case_id = s.execute(text('select case_id from "case"')).scalar_one()
    transaction_id = detail["transactions"][0]["transactionId"]
    assert detail["transactions"][0]["match"]["status"] == "unmatched"
    view = service.resolve_match(db, ctx, transaction_id, case_id, now=lambda: NOW)
    assert (view["match"]["status"], view["match"]["caseId"]) == ("matched", case_id)


def test_resolve_with_no_case_clears_to_unmatched(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv("Date,Narration,Debit,Credit", "2026-02-01,ref INV-500,,500.00")
    uploaded = service.ingest_statement(db, ctx, "ref.csv", data, now=lambda: NOW)
    with db.begin() as s:
        detail = service.get_statement(s, ctx, uploaded["statementId"])
    transaction_id = detail["transactions"][0]["transactionId"]
    assert detail["transactions"][0]["match"]["status"] == "matched"
    view = service.resolve_match(db, ctx, transaction_id, None, now=lambda: NOW)
    assert view["match"] == {
        "status": "unmatched",
        "caseId": None,
        "comparedValues": {"transactionAmount": "500.00"},
        "allocations": [],
        "unallocated": None,
        "resolvedBy": ctx.user_id,  # type: ignore[attr-defined]
        "resolvedAt": NOW.isoformat(),
    }


def test_resolve_refuses_a_debit(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    data = _csv("Date,Debit,Credit", "2026-02-01,1200.00,")
    uploaded = service.ingest_statement(db, ctx, "debit.csv", data, now=lambda: NOW)
    with db.begin() as s:
        detail = service.get_statement(s, ctx, uploaded["statementId"])
        case_id = s.execute(text('select case_id from "case"')).scalar_one()
    transaction_id = detail["transactions"][0]["transactionId"]
    with pytest.raises(AppError) as exc:
        service.resolve_match(db, ctx, transaction_id, case_id, now=lambda: NOW)
    assert exc.value.code == "validation_failed"


def test_resolve_with_a_case_from_another_workspace_is_not_found(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    transaction_id, _ = _unmatched_transaction_id(db, ctx)
    with db.begin() as s:
        other_ws = make_workspace(s, "Other")
        other_user = make_user(s, other_ws)
        other_buyer = make_buyer(s, other_ws)
        other_case = make_case(s, other_ws, other_buyer, other_user, number="C-000900")
    with pytest.raises(AppError) as exc:
        service.resolve_match(db, ctx, transaction_id, other_case.case_id, now=lambda: NOW)
    assert exc.value.code == "not_found"


def test_resolve_unknown_transaction_is_not_found(migrated_db: Database) -> None:
    db, ctx = _env(migrated_db)
    with pytest.raises(AppError) as exc:
        service.resolve_match(db, ctx, "does-not-exist", None, now=lambda: NOW)
    assert exc.value.code == "not_found"
