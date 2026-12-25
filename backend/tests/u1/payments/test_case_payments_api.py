"""``GET /cases/{id}/payments``: what the bank says about one case, after reconciliation."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from app.platform.db import Database
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.payments.test_payments_api import _case_with_invoice, _upload

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    return signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")


def _csv(*rows: str) -> bytes:
    return "\n".join(["Date,Narration,Debit,Credit", *rows]).encode()


def test_a_case_with_no_payments_is_unpaid(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="1180.00", invoice_date="2026-01-01")
    body = client.get(f"/v1/cases/{case_id}/payments").json()
    assert body == {
        "caseId": case_id,
        "status": "unpaid",
        "invoiceTotal": "1180.00",
        "received": "0.00",
        "adjusted": "0.00",
        "outstanding": "1180.00",
        "payments": [],
        "adjustments": [],
    }


def test_part_payments_across_statements_add_up_to_paid(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="1180.00", invoice_date="2026-01-01")
    assert (
        _upload(client, "jan.csv", _csv("2026-01-05,Part payment INV-500,,1000.00")).status_code
        == 201
    )
    first = client.get(f"/v1/cases/{case_id}/payments").json()
    assert (first["status"], first["received"], first["outstanding"]) == (
        "part-paid",
        "1000.00",
        "180.00",
    )

    assert _upload(client, "feb.csv", _csv("2026-02-02,Balance INV-500,,180.00")).status_code == 201
    second = client.get(f"/v1/cases/{case_id}/payments").json()
    assert (second["status"], second["received"], second["outstanding"]) == (
        "paid",
        "1180.00",
        "0.00",
    )
    assert [p["amount"] for p in second["payments"]] == ["1000.00", "180.00"]
    assert [p["statementName"] for p in second["payments"]] == ["jan.csv", "feb.csv"]
    assert {p["linkedBy"] for p in second["payments"]} == {"reconciliation"}


def test_debits_and_unrelated_credits_are_not_counted(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    _upload(
        client, "s.csv", _csv("2026-01-05,Refund INV-500,500.00,", "2026-01-06,Someone else,,77.00")
    )
    body = client.get(f"/v1/cases/{case_id}/payments").json()
    assert (body["status"], body["received"], body["payments"]) == ("unpaid", "0.00", [])


def test_a_person_linking_a_credit_counts_and_unlinking_removes_it(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    statement = _upload(client, "s.csv", _csv("2026-03-30,NEFT ACME,,520.00")).json()
    txn = client.get(f"/v1/payments/statements/{statement['statementId']}").json()["transactions"][
        0
    ]
    assert txn["match"]["status"] == "unmatched"

    client.put(f"/v1/payments/transactions/{txn['transactionId']}/match", json={"caseId": case_id})
    body = client.get(f"/v1/cases/{case_id}/payments").json()
    assert (body["status"], body["outstanding"]) == ("overpaid", "-20.00")
    assert body["payments"][0]["linkedBy"] == "person"

    client.put(f"/v1/payments/transactions/{txn['transactionId']}/match", json={"caseId": None})
    assert client.get(f"/v1/cases/{case_id}/payments").json()["status"] == "unpaid"


def test_without_a_confirmed_total_nothing_is_guessed(env) -> None:
    client, _, _ = env
    buyer = client.post("/v1/buyers", json={"name": "B"}).json()
    case = client.post(
        "/v1/cases",
        json={"buyerId": buyer["buyerId"], "poReference": "PO-1", "invoiceNumber": "INV-77"},
    ).json()
    _upload(client, "s.csv", _csv("2026-01-05,INV-77 paid,,300.00"))
    body = client.get(f"/v1/cases/{case['caseId']}/payments").json()
    assert (body["status"], body["invoiceTotal"], body["received"], body["outstanding"]) == (
        "total-unknown",
        None,
        "300.00",
        None,
    )


def test_another_workspace_cannot_see_the_case(
    env,
    settings: Settings,
    migrated_db: Database,
    tmp_path: Path,
) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    other, _, _ = signed_in(settings, migrated_db, tmp_path / "other", "owner@other.example.test")
    assert other.get(f"/v1/cases/{case_id}/payments").status_code == 404
    assert client.get("/v1/cases/no-such-case/payments").status_code == 404
