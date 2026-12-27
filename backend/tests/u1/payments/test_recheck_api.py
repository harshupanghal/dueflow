"""Matching a stored statement again after cases and invoices changed."""

from __future__ import annotations

from sqlalchemy import select

from app.platform.models import AuditEntry, ConfirmedValue
from tests.u1.apihelp import signed_in
from tests.u1.payments.test_payments_api import (  # noqa: F401 - env is a fixture
    _case_with_invoice,
    _upload,
    env,
)

CSV = b"Date,Narration,Debit,Credit\n2026-01-05,NEFT INV-500,,500.00\n2026-01-06,Rent,90.00,"


def _statement(client) -> str:
    return _upload(client, "bank.csv", CSV).json()["statementId"]


def _credit(body: dict) -> dict:
    return next(t for t in body["transactions"] if t["direction"] == "credit")


def _again(client, statement_id: str) -> dict:
    answer = client.post(f"/v1/payments/statements/{statement_id}/recheck")
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_a_case_added_later_is_found_when_a_person_asks(env) -> None:  # noqa: F811
    client, ws_id, db = env
    statement_id = _statement(client)
    path = f"/v1/payments/statements/{statement_id}"
    assert client.get(path).json()["outdated"] == 0
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")

    before = client.get(path).json()
    assert (before["outdated"], _credit(before)["match"]["status"]) == (1, "unmatched")
    after = _again(client, statement_id)
    match = _credit(after)["match"]
    assert (match["status"], match["caseId"], match["resolvedBy"]) == ("matched", case_id, None)
    assert (after["outdated"], after["counts"]["matched"]) == (0, 1)
    assert client.get(f"/v1/cases/{case_id}/payments").json()["received"] == "500.00"
    _again(client, statement_id)  # nothing left to change: not recorded again
    with db.begin() as s:
        actions = list(s.execute(select(AuditEntry.action)).scalars())
    assert actions.count("payment-statement-rechecked") == 1


def test_a_corrected_total_changes_the_status_but_never_a_chosen_case(env) -> None:  # noqa: F811
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="700.00", invoice_date="2026-01-01")
    statement_id = _statement(client)
    credit = _credit(client.get(f"/v1/payments/statements/{statement_id}").json())
    assert credit["match"]["status"] == "amount-mismatch"
    client.put(
        f"/v1/payments/transactions/{credit['transactionId']}/match", json={"caseId": case_id}
    )
    with db.begin() as s:
        total = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "invoice.invoiceTotal")
        ).scalar_one()
        total.current_value = "500.00"
    match = _credit(_again(client, statement_id))["match"]
    assert (match["status"], match["caseId"]) == ("matched", case_id)

    client.put(f"/v1/payments/transactions/{credit['transactionId']}/match", json={"caseId": None})
    assert _again(client, statement_id)["outdated"] == 0
    assert _credit(_again(client, statement_id))["match"]["caseId"] is None


def test_another_workspace_cannot_recheck_it(env, settings, migrated_db, tmp_path) -> None:  # noqa: F811
    statement_id = _statement(env[0])
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    assert other.post(f"/v1/payments/statements/{statement_id}/recheck").status_code == 404
