"""Deleting a case also settles what the payments module holds about it.

A bank credit belongs to the statement, not the case, so it stays and becomes unmatched; the case's
own credit notes and deductions go with the case.
"""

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


def test_a_case_with_a_linked_credit_can_be_deleted_and_the_credit_stays(env) -> None:
    client, ws_id, db = env
    case_id = _case_with_invoice(client, db, ws_id, total="500.00", invoice_date="2026-01-01")
    data = b"Date,Narration,Debit,Credit\n2026-01-05,NEFT INV-500,,500.00"
    statement_id = _upload(client, "s.csv", data).json()["statementId"]
    number = client.get(f"/v1/cases/{case_id}").json()["caseNumber"]

    r = client.request("DELETE", f"/v1/cases/{case_id}", json={"confirmCaseNumber": number})
    assert r.status_code == 202, r.text

    assert client.get(f"/v1/cases/{case_id}").status_code == 404
    [txn] = client.get(f"/v1/payments/statements/{statement_id}").json()["transactions"]
    assert txn["amount"] == "500.00"
    assert (txn["match"]["status"], txn["match"]["caseId"]) == ("unmatched", None)
