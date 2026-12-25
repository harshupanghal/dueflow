"""One bank receipt split by a person across several invoices, through the API."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.platform.db import Database
from app.platform.models import AppUser, PaymentAllocation
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.payments.test_payments_api import _confirm, _upload

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    buyer = client.post("/v1/buyers", json={"name": "Acme Buyer"}).json()["buyerId"]
    cases = []
    for number, total in (("INV-701", "590.00"), ("INV-702", "236.00")):
        body = {"buyerId": buyer, "poReference": f"PO-{number}", "invoiceNumber": number}
        cases.append(client.post("/v1/cases", json=body).json()["caseId"])
        with db.begin() as s:
            user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalars().first()
            assert user is not None
            s.add(_confirm(ws_id, cases[-1], user.user_id, "invoice.invoiceTotal", total))
    data = b"Date,Narration,Debit,Credit\n2026-01-05,RTGS INV-701 INV-702,,826.00\n2026-01-06,Rent,9.00,"
    statement_id = _upload(client, "s.csv", data).json()["statementId"]
    credit, debit = _transactions(client, statement_id)
    assert credit["match"]["status"] == "ambiguous"
    return client, db, statement_id, credit["transactionId"], debit["transactionId"], cases


def _transactions(client, statement_id: str):
    return client.get(f"/v1/payments/statements/{statement_id}").json()["transactions"]


def _split(client, transaction_id: str, *parts: tuple[str, str]):
    return client.put(
        f"/v1/payments/transactions/{transaction_id}/allocations",
        json={"allocations": [{"caseId": c, "amount": a} for c, a in parts]},
    )


def _owed(client, case_id: str) -> tuple[str, str, str]:
    body = client.get(f"/v1/cases/{case_id}/payments").json()
    return body["status"], body["received"], body["outstanding"]


def test_a_receipt_split_exactly_pays_both_invoices(env) -> None:
    client, _, statement_id, txn, _, (a, b) = env
    r = _split(client, txn, (a, "590"), (b, "236.00"))
    assert r.status_code == 200, r.text
    match = r.json()["match"]
    assert (match["status"], match["caseId"], match["unallocated"]) == ("split", None, "0.00")
    assert [(p["caseId"], p["caseNumber"], p["amount"]) for p in match["allocations"]] == [
        (a, "C-0001", "590.00"),
        (b, "C-0002", "236.00"),
    ]
    assert match["resolvedBy"] is not None
    assert _owed(client, a) == ("paid", "590.00", "0.00")
    assert _owed(client, b) == ("paid", "236.00", "0.00")
    [payment] = client.get(f"/v1/cases/{a}/payments").json()["payments"]
    assert (payment["amount"], payment["splitFrom"], payment["linkedBy"]) == (
        "590.00",
        "826.00",
        "person",
    )
    detail = client.get(f"/v1/payments/statements/{statement_id}").json()
    assert detail["counts"]["split"] == 1 and detail["transactions"][0] == r.json()
    totals = client.get("/v1/payments/receivables").json()["summary"]
    assert (totals["received"], totals["outstanding"]) == ("826.00", "0.00")


def test_what_is_not_allocated_is_shown_not_hidden(env) -> None:
    client, _, _, txn, _, (a, _b) = env
    match = _split(client, txn, (a, "500.00")).json()["match"]
    assert match["unallocated"] == "326.00"
    assert _owed(client, a) == ("part-paid", "500.00", "90.00")


def test_a_new_split_replaces_the_old_one(env) -> None:
    client, db, _, txn, _, (a, b) = env
    _split(client, txn, (a, "590.00"), (b, "236.00"))
    _split(client, txn, (b, "100.00"))
    assert _owed(client, a)[0] == "unpaid"
    assert _owed(client, b) == ("part-paid", "100.00", "136.00")
    with db.begin() as s:
        assert len(s.execute(select(PaymentAllocation)).all()) == 1


def test_assigning_one_case_or_clearing_removes_the_split(env) -> None:
    client, db, _, txn, _, (a, b) = env
    path = f"/v1/payments/transactions/{txn}/match"
    _split(client, txn, (a, "590.00"), (b, "236.00"))
    body = client.put(path, json={"caseId": a}).json()
    assert body["match"]["allocations"] == [] and body["match"]["unallocated"] is None
    assert _owed(client, a) == ("overpaid", "826.00", "-236.00")
    assert _owed(client, b)[0] == "unpaid"

    _split(client, txn, (a, "590.00"), (b, "236.00"))
    assert _owed(client, a)[0] == "paid"  # the single link is gone too, nothing counted twice
    assert client.put(path, json={"caseId": None}).json()["match"]["status"] == "unmatched"
    with db.begin() as s:
        assert s.execute(select(PaymentAllocation)).first() is None


@pytest.mark.parametrize(
    "amounts", [("590.00", "236.01"), ("0", "1"), ("1,000", "1"), ("1.005", "1")]
)
def test_bad_amounts_are_refused_and_nothing_changes(env, amounts: tuple[str, str]) -> None:
    client, _, statement_id, txn, _, (a, b) = env
    r = _split(client, txn, (a, amounts[0]), (b, amounts[1]))
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == ["allocations"]
    assert _transactions(client, statement_id)[0]["match"]["status"] == "ambiguous"


def test_a_split_needs_different_cases_and_at_least_one(env) -> None:
    client, _, _, txn, _, (a, _b) = env
    assert _split(client, txn).status_code == 422
    assert _split(client, txn, (a, "1"), (a, "2")).status_code == 422


def test_a_debit_an_unknown_case_and_an_unknown_line_are_refused(env) -> None:
    client, _, _, txn, debit, (a, _b) = env
    assert _split(client, debit, (a, "1")).status_code == 422
    assert _split(client, txn, ("no-such-case", "1")).status_code == 404
    assert _split(client, "no-such-line", (a, "1")).status_code == 404


def test_another_workspace_can_neither_split_nor_receive(
    env, settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    client, _, _, txn, _, (a, _b) = env
    other, _, _ = signed_in(settings, migrated_db, tmp_path / "o", "owner@other.example.test")
    assert _split(other, txn, (a, "1")).status_code == 404
    buyer = other.post("/v1/buyers", json={"name": "X"}).json()["buyerId"]
    theirs = other.post("/v1/cases", json={"buyerId": buyer, "poReference": "P"}).json()["caseId"]
    assert _split(client, txn, (theirs, "1")).status_code == 404


def test_deleting_one_case_keeps_the_other_share_and_frees_the_rest(env) -> None:
    client, _, statement_id, txn, _, (a, b) = env
    _split(client, txn, (a, "590.00"), (b, "236.00"))

    def delete(case_id: str) -> None:
        number = client.get(f"/v1/cases/{case_id}").json()["caseNumber"]
        path = f"/v1/cases/{case_id}"
        r = client.request("DELETE", path, json={"confirmCaseNumber": number})
        assert r.status_code == 202, r.text

    delete(a)
    match = _transactions(client, statement_id)[0]["match"]
    assert (match["status"], match["unallocated"], len(match["allocations"])) == (
        "split",
        "590.00",
        1,
    )
    delete(b)
    match = _transactions(client, statement_id)[0]["match"]
    assert (match["status"], match["allocations"]) == ("unmatched", [])
