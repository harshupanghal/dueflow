"""``GET /payments/receivables``: what every case is owed and for how long, with a fixed clock."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.platform.context import new_id
from app.platform.db import Database
from app.platform.models import AppUser, Case, ConfirmedValue
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.payments.test_payments_api import _confirm, _upload

pytestmark = pytest.mark.db

# 2026-03-01 00:30 in India is still 2026-02-28 in UTC: "today" must be the India date.
NOW = datetime(2026, 2, 28, 19, 0, tzinfo=UTC)


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(
        settings, migrated_db, tmp_path, "owner@acme.example.test", clock=lambda: NOW
    )
    buyer = client.post("/v1/buyers", json={"name": "Sharma Distributors"}).json()
    return client, ws_id, db, buyer["buyerId"]


def case(env, invoice: str, total: str | None = None, invoice_date: str | None = None) -> str:
    client, ws_id, db, buyer_id = env
    body = {"buyerId": buyer_id, "poReference": f"PO-{invoice}", "invoiceNumber": invoice}
    cid = str(client.post("/v1/cases", json=body).json()["caseId"])
    with db.begin() as s:
        user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalars().first()
        assert user is not None
        if total:
            s.add(_confirm(ws_id, cid, user.user_id, "invoice.invoiceTotal", total))
        if invoice_date:
            s.add(_confirm(ws_id, cid, user.user_id, "invoice.invoiceDate", invoice_date))
    return cid


def statement(env, *rows: str) -> None:
    data = "\n".join(["Date,Narration,Debit,Credit", *rows]).encode()
    assert _upload(env[0], f"{new_id()}.csv", data).status_code == 201


def test_an_empty_workspace(env) -> None:
    body = env[0].get("/v1/payments/receivables").json()
    assert body["today"] == "2026-03-01"
    assert body["items"] == []
    assert body["summary"]["outstanding"] == "0.00"


def test_every_case_with_what_it_is_owed_oldest_first(env) -> None:
    client = env[0]
    case(env, "INV-1", "1000.00", "2026-01-15")  # 45 days, part paid below
    case(env, "INV-2", "500.00", "2026-02-20")  # 9 days, unpaid
    case(env, "INV-3", "250.00", "2025-10-01")  # paid: not aged
    case(env, "INV-4")  # no confirmed total
    statement(env, "2026-02-01,NEFT INV-1,,400.00", "2026-02-02,NEFT INV-3,,250.00")

    body = client.get("/v1/payments/receivables").json()
    assert [
        (i["invoiceNumber"], i["status"], i["ageDays"], i["ageBucket"]) for i in body["items"]
    ] == [
        ("INV-1", "part-paid", 45, "31-60"),
        ("INV-2", "unpaid", 9, "0-30"),
        ("INV-3", "paid", None, None),
        ("INV-4", "total-unknown", None, None),
    ]
    first = body["items"][0]
    assert (first["buyerName"], first["invoiceTotal"], first["received"], first["outstanding"]) == (
        "Sharma Distributors",
        "1000.00",
        "400.00",
        "600.00",
    )
    summary = body["summary"]
    assert (summary["invoiced"], summary["received"], summary["outstanding"]) == (
        "1750.00",
        "650.00",
        "1100.00",
    )
    assert summary["outstandingByAge"] == {
        "0-30": "500.00",
        "31-60": "600.00",
        "61-90": "0.00",
        "90+": "0.00",
    }
    assert summary["counts"] == {
        "unpaid": 1,
        "part-paid": 1,
        "paid": 1,
        "settled": 0,
        "overpaid": 0,
        "total-unknown": 1,
    }


def test_status_narrows_the_list_but_not_the_summary(env) -> None:
    client = env[0]
    case(env, "INV-1", "1000.00", "2026-01-15")
    case(env, "INV-2", "500.00", "2026-02-20")
    statement(env, "2026-02-01,NEFT INV-1,,1000.00")
    body = client.get("/v1/payments/receivables", params={"status": "unpaid"}).json()
    assert [i["invoiceNumber"] for i in body["items"]] == ["INV-2"]
    assert body["summary"]["counts"]["paid"] == 1
    bad = client.get("/v1/payments/receivables", params={"status": "late"})
    assert bad.status_code == 422 and bad.json()["error"]["details"]["fields"] == ["status"]


def test_owed_without_an_invoice_date_is_counted_but_not_aged(env) -> None:
    case(env, "INV-9", "300.00")
    body = env[0].get("/v1/payments/receivables").json()
    assert body["items"][0]["ageDays"] is None
    assert body["summary"]["unagedOutstanding"] == "300.00"


def test_a_case_being_deleted_is_left_out(env) -> None:
    cid = case(env, "INV-1", "100.00", "2026-02-01")
    with env[2].begin() as s:
        s.get(Case, cid).deletion_status = "deleting"
    assert env[0].get("/v1/payments/receivables").json()["items"] == []


def test_only_this_workspace(
    env, settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    case(env, "INV-1", "100.00", "2026-02-01")
    other, _, _ = signed_in(settings, migrated_db, tmp_path / "o", "owner@other.example.test")
    assert other.get("/v1/payments/receivables").json()["items"] == []


def test_a_total_nobody_confirmed_is_not_money_owed(env) -> None:
    client, _, db, _ = env
    cid = case(env, "INV-9", "700.00", "2026-01-15")
    with db.begin() as s:
        value = s.execute(
            select(ConfirmedValue).where(
                ConfirmedValue.case_id == cid,
                ConfirmedValue.field_key == "invoice.invoiceTotal",
            )
        ).scalar_one()
        value.status, value.confirmed_by, value.confirmed_at = "unconfirmed", None, None
    body = client.get("/v1/payments/receivables").json()
    assert [(i["invoiceTotal"], i["status"]) for i in body["items"]] == [(None, "total-unknown")]
    assert body["summary"]["outstanding"] == "0.00"
