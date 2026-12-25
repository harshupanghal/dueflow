"""Quotations compared and purchase orders checked, through the API and the real database."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.platform.db import Database
from app.platform.models import ProcurementLine, Quotation
from app.settings import Settings
from tests.u1.apihelp import signed_in

pytestmark = pytest.mark.db

ALPHA = "Item,Description,UOM,Qty,Rate,GST\nMS-10,MS rod 10mm,kg,250.5,61.2550,18\nBOLT,Bolt M8,nos,1000,4,18\n"
BETA = "item,uom,quantity,unit price,gst\nms-10,KG,250.5,60,18\nBOLT,nos,1000,4.50,18\n"


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db, _purchase(client)


def _purchase(client, title: str = "Steel for March") -> str:
    r = client.post("/v1/procurement/purchases", json={"title": title})
    assert r.status_code == 201, r.text
    return r.json()["purchaseId"]


def _quote(client, purchase_id: str, vendor: str, csv: str, **fields: str):
    data = {"vendorName": vendor, "reference": f"Q-{vendor}", "quotedOn": "2026-01-05", **fields}
    return client.post(
        f"/v1/procurement/purchases/{purchase_id}/quotations",
        data=data,
        files={"file": ("quote.csv", csv.encode(), "text/csv")},
    )


def _order(client, quotation_id: str, csv: str, reference: str = "PO-1", day: str = "2026-01-10"):
    return client.post(
        f"/v1/procurement/quotations/{quotation_id}/orders",
        data={"reference": reference, "orderedOn": day},
        files={"file": ("po.csv", csv.encode(), "text/csv")},
    )


def _quotation(body, vendor: str):
    return next(q for q in body["quotations"] if q["vendorName"] == vendor)


def test_two_quotations_side_by_side(env) -> None:
    client, _, _, purchase = env
    first = _quote(client, purchase, "Alpha", ALPHA, freight="500", deliveryDays="7")
    assert first.status_code == 201, first.text
    assert _quotation(first.json(), "Alpha")["lowest"] is False  # nothing to compare with yet
    body = _quote(client, purchase, "Beta", BETA, freight="0").json()

    alpha, beta = _quotation(body, "Alpha"), _quotation(body, "Beta")
    # 250.5 x 61.255 = 15344.3775 -> 15344.38, plus 4000.00
    assert (alpha["goods"], alpha["tax"], alpha["freight"], alpha["total"]) == (
        "19344.38",
        "3481.99",
        "500.00",
        "23326.37",
    )
    assert (beta["goods"], beta["total"], beta["lowest"]) == ("19530.00", "23045.40", True)
    assert (alpha["deliveryDays"], beta["deliveryDays"], alpha["lowest"]) == (7, None, False)
    rod, bolt = body["items"]
    assert [p["lowest"] for p in rod["prices"]] == [False, True]
    assert [p["lowest"] for p in bolt["prices"]] == [True, False]
    assert rod["prices"][0] == {
        "quotationId": alpha["quotationId"],
        "quantity": "250.5",
        "unit": "kg",
        "unitPrice": "61.255",
        "taxRate": "18",
        "total": "15344.38",
        "lowest": False,
        "fileRow": 2,
        "source": "MS-10,MS rod 10mm,kg,250.5,61.2550,18",
    }
    assert client.get(f"/v1/procurement/purchases/{purchase}").json() == body
    [listed] = client.get("/v1/procurement/purchases").json()["items"]
    assert (listed["title"], listed["quotationCount"], listed["orderCount"]) == (
        "Steel for March",
        2,
        0,
    )


def test_freight_not_stated_leaves_the_total_unknown(env) -> None:
    client, _, _, purchase = env
    _quote(client, purchase, "Alpha", ALPHA)
    body = _quote(client, purchase, "Beta", BETA, freight="0").json()
    alpha = _quotation(body, "Alpha")
    assert (alpha["freight"], alpha["total"], alpha["unknowns"]) == (None, None, ["freight"])
    assert not any(q["lowest"] for q in body["quotations"])


def test_an_order_is_checked_against_its_quotation(env) -> None:
    client, _, _, purchase = env
    body = _quote(client, purchase, "Alpha", ALPHA, validUntil="2026-01-09").json()
    quotation_id = body["quotations"][0]["quotationId"]
    po = "item,uom,qty,rate,gst\nMS-10,kg,250.5,62,18\nNUT,nos,5,1,18\n"
    r = _order(client, quotation_id, po)
    assert r.status_code == 201, r.text
    [order] = r.json()["orders"]
    assert [(f["kind"], f["item"], f["quoteRow"], f["orderRow"]) for f in order["findings"]] == [
        ("quote-expired", None, None, None),
        ("price-higher", "MS-10", 2, 2),
        ("not-quoted", "NUT", None, 3),
        ("not-ordered", "BOLT", 3, None),
    ]
    higher = order["findings"][1]
    # 250.5 x 62 = 15531.00 against 15344.38
    assert (higher["quoted"], higher["ordered"], higher["costDifference"]) == (
        "61.255",
        "62.00",
        "186.62",
    )

    r = _order(client, quotation_id, ALPHA, "PO-2", "2026-01-09")
    assert r.json()["orders"][1]["findings"] == []
    assert client.get("/v1/procurement/purchases").json()["items"][0]["orderCount"] == 2


def test_removing_frees_the_vendor_and_the_order_number_but_keeps_the_rows(env) -> None:
    client, ws_id, db, purchase = env
    quotation_id = _quote(client, purchase, "Alpha", ALPHA).json()["quotations"][0]["quotationId"]
    order_id = _order(client, quotation_id, ALPHA).json()["orders"][0]["orderId"]
    refused = client.delete(f"/v1/procurement/quotations/{quotation_id}")
    assert (refused.status_code, refused.json()["error"]["details"]["reason"]) == (409, "has_order")

    assert client.delete(f"/v1/procurement/orders/{order_id}").json()["orders"] == []
    assert client.delete(f"/v1/procurement/orders/{order_id}").status_code == 404
    assert client.delete(f"/v1/procurement/quotations/{quotation_id}").json()["quotations"] == []
    assert client.delete(f"/v1/procurement/quotations/{quotation_id}").status_code == 404
    assert _order(client, quotation_id, ALPHA).status_code == 404

    again = _quote(client, purchase, "ALPHA", ALPHA).json()["quotations"][0]
    assert again["vendorName"] == "Alpha"  # same vendor, whatever the letter case
    assert _order(client, again["quotationId"], ALPHA).status_code == 201
    with db.begin() as s:
        kept = s.execute(select(Quotation).where(Quotation.removed_at.is_not(None))).scalars().one()
        assert kept.removed_by is not None
        assert len(s.execute(select(ProcurementLine)).scalars().all()) == 8
        actions = [e.action for e in entries_for_test(s, ws_id)]
    assert actions.count("vendor-created") == 1
    assert {"purchase-created", "quotation-added", "quotation-removed"} <= set(actions)
    assert {"order-checked", "order-removed"} <= set(actions)


def test_the_same_vendor_file_or_order_number_twice_is_refused(env) -> None:
    client, _, _, purchase = env
    quotation_id = _quote(client, purchase, "Alpha", ALPHA).json()["quotations"][0]["quotationId"]

    def reason(r) -> tuple[int, str]:
        return r.status_code, r.json()["error"]["details"]["reason"]

    assert reason(_quote(client, purchase, "alpha", BETA)) == (409, "vendor_quoted")
    assert reason(_quote(client, purchase, "Gamma", ALPHA)) == (409, "duplicate")
    _order(client, quotation_id, ALPHA, "PO-9")
    assert reason(_order(client, quotation_id, ALPHA, "po-9")) == (409, "duplicate")
    for n in range(9):
        assert _quote(client, purchase, f"V{n}", f"item,qty,rate\nA,{n + 1},1").status_code == 201
    assert reason(_quote(client, purchase, "V10", BETA)) == (409, "too_many")
    names = [v["name"] for v in client.get("/v1/procurement/vendors").json()["items"]]
    assert "Gamma" not in names and "V10" not in names  # a refused upload leaves no vendor behind


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("vendorName", "   "),
        ("vendorName", "A\x00B"),
        ("reference", "x" * 61),
        ("quotedOn", "05/01/2026"),
        ("quotedOn", "2999-01-01"),
        ("validUntil", "2026-01-04"),
        ("validUntil", "soon"),
        ("deliveryDays", "-1"),
        ("deliveryDays", "731"),
        ("freight", "1,000"),
        ("freight", "1.005"),
    ],
)
def test_terms_that_are_not_valid_name_the_field(env, field: str, value: str) -> None:
    client, _, _, purchase = env
    r = _quote(client, purchase, "Alpha", ALPHA, **{field: value})
    assert (r.status_code, r.json()["error"]["details"]["fields"]) == (422, [field])
    assert client.get(f"/v1/procurement/purchases/{purchase}").json()["quotations"] == []


def test_a_bad_file_names_the_row_and_a_bad_order_date_or_title_is_refused(env) -> None:
    client, _, _, purchase = env
    r = _quote(client, purchase, "Alpha", "item,qty,rate\nA,1,abc")
    assert r.status_code == 422
    assert r.json()["error"]["message"].startswith("Row 2: the unit price")
    quotation_id = _quote(client, purchase, "Alpha", ALPHA).json()["quotations"][0]["quotationId"]
    assert _order(client, quotation_id, ALPHA, day="2999-01-01").status_code == 422
    assert client.post("/v1/procurement/purchases", json={"title": " "}).status_code == 422
    huge = _quote(client, purchase, "Beta", "x" * (10 * 1024 * 1024 + 1))
    assert huge.status_code == 413


def test_another_workspace_sees_and_changes_nothing(
    env, settings: Settings, tmp_path: Path
) -> None:
    client, _, db, purchase = env
    quotation_id = _quote(client, purchase, "Alpha", ALPHA).json()["quotations"][0]["quotationId"]
    order_id = _order(client, quotation_id, ALPHA).json()["orders"][0]["orderId"]
    other, _, _ = signed_in(settings, db, tmp_path, "other@rival.example.test", "Rival")

    assert other.get("/v1/procurement/purchases").json() == {"items": []}
    assert other.get("/v1/procurement/vendors").json() == {"items": []}
    assert other.get(f"/v1/procurement/purchases/{purchase}").status_code == 404
    assert _quote(other, purchase, "Spy", BETA).status_code == 404
    assert _order(other, quotation_id, ALPHA, "PO-X").status_code == 404
    assert other.delete(f"/v1/procurement/quotations/{quotation_id}").status_code == 404
    assert other.delete(f"/v1/procurement/orders/{order_id}").status_code == 404
    # The same vendor name and order number are free in the other workspace.
    theirs = _quote(other, _purchase(other), "Alpha", ALPHA).json()["quotations"][0]
    assert _order(other, theirs["quotationId"], ALPHA).status_code == 201
    assert len(client.get(f"/v1/procurement/purchases/{purchase}").json()["orders"]) == 1
