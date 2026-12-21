"""Payment Intelligence through the API: upload, list and inspect a bank statement."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.platform.context import new_id
from app.platform.db import Database
from app.platform.models import AppUser, ConfirmedValue
from app.settings import Settings
from tests.u1.apihelp import signed_in

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db


def _confirm(
    workspace_id: str, case_id: str, user_id: str, field_key: str, value: str
) -> ConfirmedValue:
    return ConfirmedValue(
        confirmed_value_id=new_id(),
        workspace_id=workspace_id,
        case_id=case_id,
        field_key=field_key,
        money_affecting=True,
        original_value=value,
        current_value=value,
        status="confirmed",
        version=1,
        confirmed_by=user_id,
        confirmed_at=datetime(2026, 12, 21, tzinfo=UTC),
    )


def _case_with_invoice(client, db: Database, ws_id: str, *, total: str, invoice_date: str) -> str:
    buyer = client.post("/v1/buyers", json={"name": "Acme Buyer"}).json()
    case = client.post(
        "/v1/cases",
        json={"buyerId": buyer["buyerId"], "poReference": "PO-900", "invoiceNumber": "INV-500"},
    ).json()
    with db.begin() as s:
        user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalars().first()
        assert user is not None
        s.add(_confirm(ws_id, case["caseId"], user.user_id, "invoice.invoiceTotal", total))
        s.add(_confirm(ws_id, case["caseId"], user.user_id, "invoice.invoiceDate", invoice_date))
    return str(case["caseId"])


def _upload(client, name: str, data: bytes):
    return client.post("/v1/payments/statements", files={"file": (name, data, "text/csv")})


def test_upload_lists_and_reconciles(env) -> None:
    client, ws_id, db = env
    _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    data = "\n".join(
        [
            "Date,Narration,Debit,Credit",
            "2026-01-05,Payment for INV-500,,500.00",
            "2026-01-06,Office rent,1200.00,",
        ]
    ).encode()

    r = _upload(client, "statement.csv", data)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["rowCount"] == 2
    assert body["counts"]["matched"] == 1

    listed = client.get("/v1/payments/statements").json()
    assert len(listed["items"]) == 1
    assert listed["items"][0]["counts"]["matched"] == 1

    detail = client.get(f"/v1/payments/statements/{body['statementId']}").json()
    assert len(detail["transactions"]) == 2


def test_duplicate_upload_returns_conflict(env) -> None:
    client, _, _ = env
    data = b"Date,Debit,Credit\n2026-01-05,,500.00"
    assert _upload(client, "statement.csv", data).status_code == 201
    r = _upload(client, "statement.csv", data)
    assert r.status_code == 409


def test_unrecognized_file_returns_validation_error(env) -> None:
    client, _, _ = env
    r = _upload(client, "notes.txt", b"not a statement")
    assert r.status_code == 422


def test_get_unknown_statement_is_not_found(env) -> None:
    client, _, _ = env
    r = client.get("/v1/payments/statements/does-not-exist")
    assert r.status_code == 404


def test_resolve_assigns_and_clears_a_match(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    # Outside the 45-day window and with no reference, so ingestion leaves it unmatched.
    data = b"Date,Narration,Debit,Credit\n2026-04-01,Unreferenced,,500.00"
    uploaded = _upload(client, "unref.csv", data).json()
    detail = client.get(f"/v1/payments/statements/{uploaded['statementId']}").json()
    transaction_id = detail["transactions"][0]["transactionId"]
    assert detail["transactions"][0]["match"]["status"] == "unmatched"

    r = client.put(f"/v1/payments/transactions/{transaction_id}/match", json={"caseId": case_id})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["match"]["status"], body["match"]["caseId"]) == ("matched", case_id)
    assert body["match"]["resolvedBy"] is not None
    assert body["match"]["resolvedAt"] is not None

    cleared = client.put(f"/v1/payments/transactions/{transaction_id}/match", json={"caseId": None})
    assert cleared.status_code == 200
    cleared_match = cleared.json()["match"]
    assert (cleared_match["status"], cleared_match["caseId"]) == ("unmatched", None)
    assert cleared_match["comparedValues"] == {"transactionAmount": "500.00"}
    assert cleared_match["resolvedBy"] is not None
    assert cleared_match["resolvedAt"] is not None


def test_resolve_refuses_a_debit(env) -> None:
    client, _, _ = env
    data = b"Date,Debit,Credit\n2026-01-05,1200.00,"
    uploaded = _upload(client, "debit.csv", data).json()
    detail = client.get(f"/v1/payments/statements/{uploaded['statementId']}").json()
    transaction_id = detail["transactions"][0]["transactionId"]
    r = client.put(f"/v1/payments/transactions/{transaction_id}/match", json={"caseId": None})
    assert r.status_code == 422


def test_resolve_with_unknown_case_is_not_found(env) -> None:
    client, _, _ = env
    data = b"Date,Debit,Credit\n2026-01-05,,500.00"
    uploaded = _upload(client, "ref.csv", data).json()
    detail = client.get(f"/v1/payments/statements/{uploaded['statementId']}").json()
    transaction_id = detail["transactions"][0]["transactionId"]
    r = client.put(
        f"/v1/payments/transactions/{transaction_id}/match", json={"caseId": "does-not-exist"}
    )
    assert r.status_code == 404


def test_resolve_unknown_transaction_is_not_found(env) -> None:
    client, _, _ = env
    r = client.put("/v1/payments/transactions/does-not-exist/match", json={"caseId": None})
    assert r.status_code == 404
