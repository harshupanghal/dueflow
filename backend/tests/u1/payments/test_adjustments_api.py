"""Credit notes, TDS and buyer deductions recorded on a case, through the API."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.platform.db import Database
from app.platform.models import Case, CaseAdjustment
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.payments.test_payments_api import _case_with_invoice, _upload

pytestmark = pytest.mark.db

# 2026-03-01 00:30 in India is still 2026-02-28 in UTC: "today" must be the India date.
NOW = datetime(2026, 2, 28, 19, 0, tzinfo=UTC)
TDS = {"kind": "tds", "amount": "118.00", "date": "2026-02-10", "reference": "Q4 26AS"}


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(
        settings, migrated_db, tmp_path, "owner@acme.example.test", clock=lambda: NOW
    )
    case_id = _case_with_invoice(client, db, ws_id, total="1180.00", invoice_date="2026-01-01")
    return client, ws_id, db, case_id


def _credit(client, amount: str) -> None:
    data = f"Date,Narration,Debit,Credit\n2026-02-05,NEFT INV-500,,{amount}".encode()
    assert _upload(client, "s.csv", data).status_code == 201


def _record(client, case_id: str, **changes):
    return client.post(f"/v1/cases/{case_id}/adjustments", json={**TDS, **changes})


def _history(client, case_id: str) -> list[str]:
    timeline = client.get(f"/v1/cases/{case_id}").json()["timeline"]
    return [e["summary"] for e in timeline if e["kind"] == "adjustment"]


def test_tds_and_a_credit_note_settle_a_short_payment(env) -> None:
    client, _, _, case_id = env
    _credit(client, "1000.00")
    first = _record(client, case_id)
    assert first.status_code == 201, first.text
    assert (first.json()["status"], first.json()["outstanding"]) == ("part-paid", "62.00")

    body = _record(
        client, case_id, kind="credit-note", amount="62", reference="CN-7", note=" 2 rejected "
    ).json()
    assert (body["status"], body["received"], body["adjusted"], body["outstanding"]) == (
        "settled",
        "1000.00",
        "180.00",
        "0.00",
    )
    assert [(a["kind"], a["amount"], a["note"]) for a in body["adjustments"]] == [
        ("tds", "118.00", None),
        ("credit-note", "62.00", "2 rejected"),
    ]
    assert client.get(f"/v1/cases/{case_id}/payments").json() == body


def test_recording_is_audited_and_in_the_history_and_never_moves_the_case(env) -> None:
    client, ws_id, db, case_id = env
    before = client.get(f"/v1/cases/{case_id}").json()
    _record(client, case_id)
    after = client.get(f"/v1/cases/{case_id}").json()
    assert (after["state"], after["contentVersion"]) == (before["state"], before["contentVersion"])
    assert _history(client, case_id) == ["TDS recorded: 118.00"]
    with db.begin() as s:
        assert "adjustment-recorded" in [a.action for a in entries_for_test(s, ws_id)]


def test_removing_restores_what_is_due_and_keeps_who_removed_it(env) -> None:
    client, ws_id, db, case_id = env
    adjustment_id = _record(client, case_id).json()["adjustments"][0]["adjustmentId"]
    path = f"/v1/cases/{case_id}/adjustments/{adjustment_id}"
    body = client.request("DELETE", path).json()
    assert (body["status"], body["outstanding"], body["adjustments"]) == ("unpaid", "1180.00", [])
    assert client.request("DELETE", path).status_code == 404  # already removed

    with db.begin() as s:
        row = s.execute(select(CaseAdjustment)).scalar_one()
        assert row.removed_at is not None and row.removed_by is not None
        assert "adjustment-removed" in [a.action for a in entries_for_test(s, ws_id)]
    assert set(_history(client, case_id)) == {"TDS recorded: 118.00", "TDS removed: 118.00"}


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"kind": "discount"}, "kind"),
        ({"amount": "0"}, "amount"),
        ({"amount": "1,000"}, "amount"),
        ({"amount": "1180.01"}, "amount"),  # more than the invoice
        ({"date": "2026-03-02"}, "date"),  # tomorrow in India
        ({"date": "10/02/2026"}, "date"),
        ({"reference": "x" * 101}, "reference"),
        ({"note": "x" * 501}, "note"),
    ],
)
def test_bad_input_is_refused_and_nothing_is_stored(env, changes: dict[str, str], field) -> None:
    client, _, db, case_id = env
    r = _record(client, case_id, **changes)
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == [field]
    with db.begin() as s:
        assert s.execute(select(CaseAdjustment)).first() is None


def test_todays_india_date_is_accepted(env) -> None:
    client, _, _, case_id = env
    assert _record(client, case_id, date="2026-03-01").status_code == 201


def test_the_same_entry_twice_is_refused_until_it_is_removed(env) -> None:
    client, _, _, case_id = env
    first = _record(client, case_id).json()["adjustments"][0]["adjustmentId"]
    again = _record(client, case_id, amount="118")
    assert again.status_code == 409 and again.json()["error"]["details"]["reason"] == "duplicate"
    assert _record(client, case_id, reference="Q3 26AS").status_code == 201
    client.request("DELETE", f"/v1/cases/{case_id}/adjustments/{first}")
    assert _record(client, case_id).status_code == 201


def test_receivables_show_adjustments_and_still_add_up(env) -> None:
    client, _, _, case_id = env
    _credit(client, "1000.00")
    _record(client, case_id)
    body = client.get("/v1/payments/receivables").json()
    assert (body["items"][0]["adjusted"], body["items"][0]["outstanding"]) == ("118.00", "62.00")
    assert (body["summary"]["adjusted"], body["summary"]["outstanding"]) == ("118.00", "62.00")

    _record(client, case_id, kind="buyer-deduction", amount="62.00")
    settled = client.get("/v1/payments/receivables", params={"status": "settled"}).json()
    assert [i["ageDays"] for i in settled["items"]] == [None]
    assert settled["summary"]["counts"]["settled"] == 1


def test_a_case_being_deleted_refuses_changes(env) -> None:
    client, _, db, case_id = env
    with db.begin() as s:
        s.get(Case, case_id).deletion_status = "deleting"
    assert _record(client, case_id).status_code == 409


def test_deleting_the_case_removes_its_adjustments(env) -> None:
    client, _, db, case_id = env
    _record(client, case_id)
    number = client.get(f"/v1/cases/{case_id}").json()["caseNumber"]
    r = client.request("DELETE", f"/v1/cases/{case_id}", json={"confirmCaseNumber": number})
    assert r.status_code == 202, r.text
    with db.begin() as s:
        assert s.execute(select(CaseAdjustment)).first() is None


def test_another_workspace_can_neither_record_nor_remove(
    env, settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    client, _, _, case_id = env
    adjustment_id = _record(client, case_id).json()["adjustments"][0]["adjustmentId"]
    other, _, _ = signed_in(settings, migrated_db, tmp_path / "o", "owner@other.example.test")
    assert _record(other, case_id).status_code == 404
    path = f"/v1/cases/{case_id}/adjustments/{adjustment_id}"
    assert other.request("DELETE", path).status_code == 404
    assert len(client.get(f"/v1/cases/{case_id}/payments").json()["adjustments"]) == 1


def test_an_adjustment_is_only_removed_through_its_own_case(env) -> None:
    client, _, _, case_id = env
    adjustment_id = _record(client, case_id).json()["adjustments"][0]["adjustmentId"]
    buyer = client.post("/v1/buyers", json={"name": "Second Buyer"}).json()
    other = client.post(
        "/v1/cases", json={"buyerId": buyer["buyerId"], "poReference": "PO-2"}
    ).json()["caseId"]
    path = f"/v1/cases/{other}/adjustments/{adjustment_id}"
    assert client.request("DELETE", path).status_code == 404
