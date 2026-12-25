"""Deliveries recorded against orders, and what they say about a vendor, through the API."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.audit.recorder import entries_for_test
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import OrderReceipt
from app.rules.dates import india_today
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.procurement.test_procurement_api import ALPHA, _order, _purchase, _quote

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    purchase = _purchase(client)
    body = _quote(client, purchase, "Alpha", ALPHA, deliveryDays="7").json()
    quotation_id = body["quotations"][0]["quotationId"]
    # Ordered 2026-01-10 with 7 days quoted: expected on 2026-01-17.
    order_id = _order(client, quotation_id, ALPHA).json()["orders"][0]["orderId"]
    return client, ws_id, db, purchase, quotation_id, order_id


def _receive(client, order_id: str, day: str, reference: str | None = None, **quantities: str):
    lines = [{"item": k.replace("_", "-"), "quantity": v} for k, v in quantities.items()]
    return client.post(
        f"/v1/procurement/orders/{order_id}/receipts",
        json={"receivedOn": day, "reference": reference, "lines": lines},
    )


def test_part_deliveries_add_up_until_the_order_is_complete(env) -> None:
    client, _, _, _, _, order_id = env
    r = _receive(client, order_id, "2026-01-15", "GRN-1", MS_10="250.5", bolt="600")
    assert r.status_code == 201, r.text
    d = r.json()["orders"][0]["delivery"]
    assert (d["status"], d["timing"], d["expectedOn"], d["completedOn"]) == (
        "part-received",
        "overdue",
        "2026-01-17",
        None,
    )
    assert d["items"][1] == {
        "item": "BOLT",
        "unit": "nos",
        "ordered": "1000",
        "received": "600",
        "outstanding": "400",
    }
    d = _receive(client, order_id, "2026-01-20", BOLT="450").json()["orders"][0]["delivery"]
    assert (d["status"], d["timing"], d["completedOn"], d["daysLate"]) == (
        "received",
        "late",
        "2026-01-20",
        3,
    )
    assert d["items"][1]["outstanding"] == "-50"  # more than ordered is shown, not refused
    assert [(x["reference"], x["lines"]) for x in d["receipts"]] == [
        ("GRN-1", [{"item": "MS-10", "quantity": "250.5"}, {"item": "BOLT", "quantity": "600"}]),
        (None, [{"item": "BOLT", "quantity": "450"}]),
    ]


def test_removing_a_delivery_reopens_the_order_and_keeps_the_row(env) -> None:
    client, ws_id, db, _, quotation_id, order_id = env
    d = _receive(client, order_id, "2026-01-16", MS_10="250.5", BOLT="1000").json()["orders"][0]
    assert (d["delivery"]["timing"], d["delivery"]["daysLate"]) == ("on-time", -1)
    receipt_id = d["delivery"]["receipts"][0]["receiptId"]
    refused = client.delete(f"/v1/procurement/orders/{order_id}")
    assert (refused.status_code, refused.json()["error"]["details"]["reason"]) == (
        409,
        "has_receipt",
    )
    d = client.delete(f"/v1/procurement/receipts/{receipt_id}").json()["orders"][0]["delivery"]
    assert (d["status"], d["receipts"]) == ("waiting", [])
    assert client.delete(f"/v1/procurement/receipts/{receipt_id}").status_code == 404
    assert client.delete(f"/v1/procurement/orders/{order_id}").status_code == 200
    assert _receive(client, order_id, "2026-01-16", BOLT="1").status_code == 404
    with db.begin() as s:
        assert s.execute(select(OrderReceipt)).scalars().one().removed_by is not None
        actions = [e.action for e in entries_for_test(s, ws_id)]
    assert {"receipt-recorded", "receipt-removed"} <= set(actions)


@pytest.mark.parametrize(
    ("day", "quantities", "field"),
    [
        ("2026-01-09", {"BOLT": "1"}, "receivedOn"),  # before the order
        ("2999-01-01", {"BOLT": "1"}, "receivedOn"),
        ("2026-01-15", {}, "lines"),
        ("2026-01-15", {"NUT": "1"}, "lines"),
        ("2026-01-15", {"BOLT": "1", "bolt": "2"}, "lines"),
        ("2026-01-15", {"BOLT": "0"}, "lines"),
        ("2026-01-15", {"BOLT": "1,000"}, "lines"),
    ],
)
def test_a_delivery_that_cannot_be_right_is_refused(env, day, quantities, field) -> None:
    client, _, _, _, _, order_id = env
    r = _receive(client, order_id, day, **quantities)
    assert (r.status_code, r.json()["error"]["details"]["fields"]) == (422, [field])


def test_the_same_delivery_twice_is_refused(env) -> None:
    client, _, _, _, _, order_id = env
    assert _receive(client, order_id, "2026-01-15", "G1", BOLT="5").status_code == 201
    assert _receive(client, order_id, "2026-01-15", "G1", BOLT="5.0").status_code == 409
    assert _receive(client, order_id, "2026-01-15", "G2", BOLT="5").status_code == 201


def test_vendor_history_shows_deliveries_and_price_changes(env) -> None:
    client, _, _, purchase, _, order_id = env
    _receive(client, order_id, "2026-01-20", MS_10="250.5", BOLT="1000")
    later = _purchase(client, "Steel for April")
    dearer = "item,uom,qty,rate,gst\nms-10,kg,100,64.3178,18\n"
    q = _quote(client, later, "alpha", dearer, quotedOn="2026-02-05", reference="Q-2").json()
    today = india_today(utc_now()).isoformat()
    assert _order(client, q["quotations"][0]["quotationId"], ALPHA, "PO-2", today).is_success
    _quote(client, later, "Beta", "item,qty,rate\nA,1,1")

    alpha, beta = client.get("/v1/procurement/vendors").json()["items"]
    assert (alpha["name"], alpha["quotationCount"], alpha["orderCount"]) == ("Alpha", 2, 2)
    # The second quotation states no delivery time, so its order is never called late.
    assert alpha["deliveries"] == {"on-time": 0, "late": 1, "overdue": 0, "due": 0, "no-date": 1}
    assert (beta["orderCount"], sum(beta["deliveries"].values())) == (0, 0)

    view = client.get(f"/v1/procurement/vendors/{alpha['vendorId']}").json()
    assert {k: view[k] for k in alpha} == alpha
    newest, oldest = view["orders"]
    assert (newest["reference"], newest["purchaseTitle"], newest["timing"]) == (
        "PO-2",
        "Steel for April",
        "no-date",
    )
    assert newest["differences"] == 3  # price, quantity, and an item not quoted
    assert (oldest["purchaseId"], oldest["daysLate"], oldest["differences"]) == (purchase, 3, 0)
    bolt, rod = view["items"]
    assert (bolt["item"], len(bolt["prices"]), bolt["prices"][0]["change"]) == ("BOLT", 1, None)
    # 61.255 -> 64.3178 is +3.0628, 5.0001...%
    assert [(p["unitPrice"], p["change"], p["changePercent"]) for p in rod["prices"]] == [
        ("64.3178", "3.0628", "5.0"),
        ("61.255", None, None),
    ]


def test_another_workspace_sees_and_records_nothing(env, settings: Settings, tmp_path) -> None:
    client, _, db, _, _, order_id = env
    receipt = _receive(client, order_id, "2026-01-15", BOLT="5").json()["orders"][0]["delivery"]
    vendor_id = client.get("/v1/procurement/vendors").json()["items"][0]["vendorId"]
    other, _, _ = signed_in(settings, db, tmp_path, "other@rival.example.test", "Rival")
    assert other.get(f"/v1/procurement/vendors/{vendor_id}").status_code == 404
    assert _receive(other, order_id, "2026-01-15", BOLT="1").status_code == 404
    receipt_id = receipt["receipts"][0]["receiptId"]
    assert other.delete(f"/v1/procurement/receipts/{receipt_id}").status_code == 404


def test_the_vendor_list_costs_the_same_queries_however_many_vendors(env) -> None:
    client, _, db, purchase, _, _ = env
    seen: list[str] = []
    event.listen(db.engine, "before_cursor_execute", lambda *a: seen.append(a[2]))

    def cost() -> int:
        seen.clear()
        assert client.get("/v1/procurement/vendors").status_code == 200
        return len(seen)

    before = cost()
    for n in range(3):
        body = _quote(client, purchase, f"V{n}", f"item,qty,rate\nA,{n + 1},1").json()
        day = (india_today(utc_now()) - timedelta(days=n)).isoformat()
        quotation_id = body["quotations"][-1]["quotationId"]
        assert _order(client, quotation_id, ALPHA, f"PO-V{n}", day).status_code == 201
    assert cost() == before
