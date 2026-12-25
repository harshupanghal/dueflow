"""Customer orders from upload to delivery, and why each needs attention, through the API."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.audit.recorder import entries_for_test
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import AppUser, OrderDispatch, SalesOrder
from app.rules.dates import india_today
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.procurement.test_procurement_api import _order as _place
from tests.u1.procurement.test_procurement_api import _purchase, _quote

pytestmark = pytest.mark.db

LINES = "item,description,unit,qty\nGEAR-1,Gear 40T,nos,40\nGEAR-2,Gear 20T,nos,10\n"
MATERIALS = "item,unit,needed,available\nROD,kg,100,40\nBOLT,nos,80,80\n"
TODAY = india_today(utc_now())


def _day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    buyer = client.post("/v1/buyers", json={"name": "Zenith"}).json()["buyerId"]
    return client, ws_id, db, buyer


def _add(client, buyer: str, reference: str = "Z-1", due: str = "", csv: str = LINES, **fields):
    data = {"buyerId": buyer, "reference": reference, "orderedOn": _day(-30), "dueOn": due}
    return client.post(
        "/v1/orders",
        data={**data, **fields},
        files={"file": ("order.csv", csv.encode(), "text/csv")},
    )


def _dispatch(client, order_id: str, day: str, reference: str | None = None, **quantities: str):
    lines = [{"item": k.replace("_", "-"), "quantity": v} for k, v in quantities.items()]
    return client.post(
        f"/v1/orders/{order_id}/dispatches",
        json={"dispatchedOn": day, "reference": reference, "lines": lines},
    )


def _materials(client, order_id: str, csv: str = MATERIALS, as_of: str | None = None):
    return client.post(
        f"/v1/orders/{order_id}/materials",
        data={"asOf": as_of or _day(-5)},
        files={"file": ("stock.csv", csv.encode(), "text/csv")},
    )


def _purchase_order(client, days: str, ordered: str, reference: str = "PO-1") -> str:
    """A purchase order for 50 kg of ROD, expected ``days`` after ``ordered``."""
    rod = "item,unit,qty,rate\nrod,kg,50,60\n"
    purchase = _purchase(client, f"Rod {reference}")
    q = _quote(client, purchase, "Alpha", rod, deliveryDays=days, reference=reference).json()
    placed = _place(client, q["quotations"][0]["quotationId"], rod, reference, ordered)
    assert placed.status_code == 201, placed.text
    return placed.json()["orders"][0]["orderId"]


def _kinds(body) -> list[tuple[str, str | None, int | None, str | None]]:
    return [(r["kind"], r["subject"], r["days"], r["quantity"]) for r in body["reasons"]]


def test_from_upload_to_proof_of_delivery(env) -> None:
    client, ws_id, db, buyer = env
    r = _add(client, buyer, due=_day(-3))
    assert r.status_code == 201, r.text
    body = r.json()
    order_id = body["salesOrderId"]
    assert (body["state"], _kinds(body)) == ("attention", [("dispatch-overdue", None, 3, None)])
    assert body["unknowns"] == ["assignee"]
    assert body["lines"][0]["source"] == "GEAR-1,Gear 40T,nos,40"

    body = _dispatch(client, order_id, _day(-4), "DC-1", gear_1="40", GEAR_2="4").json()
    assert (body["itemsDispatched"], body["lines"][1]["outstanding"]) == (1, "6")
    assert _kinds(body)[0][0] == "dispatch-overdue"
    body = _dispatch(client, order_id, _day(-2), GEAR_2="6").json()
    assert _kinds(body) == [("delivery-unconfirmed", None, 3, None)]

    first, second = body["dispatches"]
    url = f"/v1/orders/{order_id}/dispatches"
    proof = {"deliveredOn": _day(-3), "reference": "POD-9"}
    body = client.put(f"{url}/{first['dispatchId']}/delivery", json=proof).json()
    assert (body["state"], body["lines"][1]["delivered"]) == ("attention", "4")
    assert body["dispatches"][0]["proofReference"] == "POD-9"
    body = client.put(
        f"{url}/{second['dispatchId']}/delivery", json={"deliveredOn": _day(-1)}
    ).json()
    assert (body["state"], body["deliveredOn"], body["reasons"]) == ("delivered", _day(-1), [])

    body = client.put(f"{url}/{second['dispatchId']}/delivery", json={"deliveredOn": None}).json()
    assert (body["state"], body["deliveredOn"]) == ("attention", None)
    body = client.delete(f"{url}/{second['dispatchId']}").json()
    assert body["lines"][1]["outstanding"] == "6"
    assert client.delete(f"{url}/{second['dispatchId']}").status_code == 404
    with db.begin() as s:
        kept = s.execute(select(OrderDispatch).where(OrderDispatch.removed_at.is_not(None)))
        assert kept.scalars().one().removed_by is not None
        actions = {e.action for e in entries_for_test(s, ws_id)}
    assert {
        "sales-order-added", "dispatch-recorded", "dispatch-delivered", "dispatch-removed"
    } <= actions  # fmt: skip


def test_an_order_without_a_promised_date_is_unknown_until_it_is_planned(env) -> None:
    client, _, _, buyer = env
    body = _add(client, buyer).json()
    assert (body["state"], body["dueOn"], body["unknowns"]) == (
        "unknown",
        None,
        ["due-date", "assignee"],
    )
    plan = {
        "dueOn": _day(10),
        "milestones": [
            {"kind": "material-ready", "dueOn": _day(-8), "doneOn": _day(-6)},
            {"kind": "production-done", "dueOn": _day(-2)},
            {"kind": "inspection-done", "dueOn": _day(12)},
        ],
    }
    url = f"/v1/orders/{body['salesOrderId']}"
    body = client.put(f"{url}/plan", json=plan).json()
    assert _kinds(body) == [
        ("milestone-overdue", "production-done", 2, None),
        ("milestone-after-due", "inspection-done", 2, None),
    ]
    assert body["milestones"][0] == plan["milestones"][0]
    body = client.put(f"{url}/plan", json={"dueOn": _day(10), "milestones": []}).json()
    assert (body["state"], body["milestones"][0]["doneOn"]) == ("clear", None)


def test_material_short_until_a_linked_purchase_order_covers_it(env) -> None:
    client, _, _, buyer = env
    order_id = _add(client, buyer, due=_day(10)).json()["salesOrderId"]
    body = _materials(client, order_id).json()
    assert _kinds(body) == [("material-short", "ROD", None, "60")]
    assert [i["status"] for i in body["materials"]["items"]] == ["short", "ready"]

    po = _purchase_order(client, "10", _day(-20))  # was expected 10 days ago
    body = client.put(f"/v1/orders/{order_id}/supplies", json={"orderIds": [po]}).json()
    assert _kinds(body) == [("material-short", "ROD", None, "10"), ("supply-overdue", "PO-1", 10, None)]  # fmt: skip
    received = {"receivedOn": _day(-1), "lines": [{"item": "ROD", "quantity": "50"}]}
    assert client.post(f"/v1/procurement/orders/{po}/receipts", json=received).status_code == 201
    body = client.get(f"/v1/orders/{order_id}").json()
    rod = body["materials"]["items"][0]
    assert (rod["arrived"], rod["coming"], rod["short"]) == ("50", "0", "10")
    assert _kinds(body) == [("material-short", "ROD", None, "10")]

    # A newer list replaces the old one; the goods received before its date are already in it.
    body = _materials(client, order_id, "item,unit,needed,available\nROD,kg,100,100\n", _day(0))
    assert (body.json()["state"], len(body.json()["materials"]["items"])) == ("clear", 1)
    assert body.json()["materials"]["items"][0]["arrived"] == "0"


def test_material_recorded_as_ready_settles_the_list(env) -> None:
    client, _, _, buyer = env
    order_id = _add(client, buyer, due=_day(10)).json()["salesOrderId"]
    assert _materials(client, order_id).json()["materials"]["settledOn"] is None
    url = f"/v1/orders/{order_id}/plan"
    for done, settled, state in ((_day(-6), None, "attention"), (_day(-5), _day(-5), "clear")):
        steps = [{"kind": "material-ready", "doneOn": done}]
        body = client.put(url, json={"dueOn": _day(10), "milestones": steps}).json()
        assert (body["materials"]["settledOn"], body["state"]) == (settled, state)


def test_a_supply_expected_too_late_or_without_a_date(env) -> None:
    client, _, _, buyer = env
    order_id = _add(client, buyer, due=_day(10)).json()["salesOrderId"]
    late = _purchase_order(client, "15", _day(0), "PO-1")
    undated = _purchase_order(client, "", _day(-1), "PO-2")
    url = f"/v1/orders/{order_id}/supplies"
    body = client.put(url, json={"orderIds": [late, undated, late]}).json()
    assert _kinds(body) == [("supply-late", "PO-1", 5, None)]
    assert body["unknowns"] == ["assignee", "supply-date"]
    assert [s["reference"] for s in body["supplies"]] == ["PO-1", "PO-2"]
    listed = client.get("/v1/procurement/orders").json()["items"]
    assert listed == body["supplies"]
    assert client.put(url, json={"orderIds": ["nope"]}).status_code == 404
    too_many = client.put(url, json={"orderIds": [str(n) for n in range(21)]})
    assert too_many.status_code == 422
    # A purchase order removed later no longer counts, and the link does not break the page.
    assert client.delete(f"/v1/procurement/orders/{late}").status_code == 200
    assert client.get(f"/v1/orders/{order_id}").json()["reasons"] == []


def test_who_is_responsible(env, settings: Settings, tmp_path: Path) -> None:
    client, ws_id, db, buyer = env
    order_id = _add(client, buyer, due=_day(5)).json()["salesOrderId"]
    member, _, _ = signed_in(
        settings,
        db,
        tmp_path,
        "member@acme.example.test",
        role="accounts-executive",
        workspace_id=ws_id,
    )
    with db.begin() as s:
        ids = {u.role: u.user_id for u in s.execute(select(AppUser)).scalars()}
    url = f"/v1/orders/{order_id}/assignee"
    body = member.put(url, json={"userId": ids["accounts-executive"]}).json()
    assert body["assignee"] == {
        "userId": ids["accounts-executive"],
        "email": "member@acme.example.test",
    }
    assert (body["unknowns"], body["allowedActions"]) == ([], [])
    assert client.get(f"/v1/orders/{order_id}").json()["allowedActions"] == ["assign-others"]
    assert member.put(url, json={"userId": ids["owner"]}).status_code == 403
    assert client.put(url, json={"userId": ids["owner"]}).status_code == 200
    assert client.put(url, json={"userId": "nobody"}).status_code == 404
    assert client.put(url, json={"userId": ids["accounts-executive"]}).status_code == 200
    with db.begin() as s:
        user = s.get(AppUser, ids["accounts-executive"])
        assert user is not None
        user.status = "removed"
    body = client.get(f"/v1/orders/{order_id}").json()
    assert (body["assignee"], body["unknowns"]) == (None, ["assignee"])
    assert client.put(url, json={"userId": ids["accounts-executive"]}).status_code == 404
    assert client.put(url, json={"userId": None}).json()["assignee"] is None


def test_the_list_puts_the_longest_late_first_without_a_query_per_order(env) -> None:
    client, _, db, buyer = env
    seen: list[str] = []
    listener = lambda *args: seen.append(args[2])  # noqa: E731
    counts = []
    for reference, due in (("A", _day(9)), ("B", _day(-1)), ("C", ""), ("D", _day(-9))):
        order_id = _add(client, buyer, reference, due).json()["salesOrderId"]
        _materials(client, order_id, "item,needed,available\nX,1,1\n")
        seen.clear()
        event.listen(db.engine, "before_cursor_execute", listener)
        body = client.get("/v1/orders").json()
        event.remove(db.engine, "before_cursor_execute", listener)
        counts.append(len(seen))
    assert [o["reference"] for o in body["items"]] == ["D", "B", "C", "A"]
    assert len(set(counts)) == 1


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"reference": " "}, "reference"),
        ({"orderedOn": _day(1)}, "orderedOn"),
        ({"due": _day(-31)}, "dueOn"),
        ({"due": "soon"}, "dueOn"),
        ({"csv": "item,qty\nA,0\n"}, "file"),
    ],
)
def test_an_order_that_cannot_be_right_is_refused(env, fields, field) -> None:
    client, _, _, buyer = env
    r = _add(client, buyer, **fields)
    assert (r.status_code, r.json()["error"]["details"]["fields"]) == (422, [field])


def test_changes_that_cannot_be_right_are_refused(env) -> None:
    client, _, _, buyer = env
    order_id = _add(client, buyer).json()["salesOrderId"]
    assert _dispatch(client, order_id, _day(-31), GEAR_1="1").status_code == 422
    assert _dispatch(client, order_id, _day(1), GEAR_1="1").status_code == 422
    assert _dispatch(client, order_id, _day(0), NUT="1").status_code == 422
    sent = _dispatch(client, order_id, _day(-5), GEAR_1="1").json()["dispatches"][0]["dispatchId"]
    url = f"/v1/orders/{order_id}/dispatches/{sent}/delivery"
    assert client.put(url, json={"deliveredOn": _day(-6)}).status_code == 422
    done_later = {"milestones": [{"kind": "production-done", "doneOn": _day(1)}]}
    assert client.put(f"/v1/orders/{order_id}/plan", json=done_later).status_code == 422
    unknown_step = {"milestones": [{"kind": "painted"}]}
    assert client.put(f"/v1/orders/{order_id}/plan", json=unknown_step).status_code == 422
    assert _materials(client, order_id, "item,needed\nA,1\n").status_code == 422
    assert _materials(client, order_id, as_of=_day(1)).status_code == 422


def test_an_order_number_is_used_once_per_buyer_until_it_is_removed(env) -> None:
    client, _, db, buyer = env
    order_id = _add(client, buyer, "Z-1").json()["salesOrderId"]
    assert _add(client, buyer, "z-1").status_code == 409
    other = client.post("/v1/buyers", json={"name": "Other"}).json()["buyerId"]
    assert _add(client, other, "Z-1").status_code == 201
    assert client.delete(f"/v1/orders/{order_id}").status_code == 204
    assert client.get(f"/v1/orders/{order_id}").status_code == 404
    assert _dispatch(client, order_id, _day(-1), GEAR_1="1").status_code == 404
    assert _add(client, buyer, "Z-1").status_code == 201
    with db.begin() as s:
        removed = s.get(SalesOrder, order_id)
        assert removed is not None
        assert removed.removed_by is not None


def test_invoice_cases_with_the_same_buyer_and_order_number_are_shown(env) -> None:
    client, _, _, buyer = env
    order_id = _add(client, buyer, "Z-1").json()["salesOrderId"]
    case = client.post("/v1/cases", json={"buyerId": buyer, "poReference": "z-1"}).json()
    client.post("/v1/cases", json={"buyerId": buyer, "poReference": "Z-2"})
    shown = client.get(f"/v1/orders/{order_id}").json()["cases"]
    assert [c["caseId"] for c in shown] == [case["caseId"]]


def test_another_workspace_sees_and_changes_nothing(env, settings, tmp_path) -> None:
    client, _, db, buyer = env
    order_id = _add(client, buyer).json()["salesOrderId"]
    sent = _dispatch(client, order_id, _day(-5), GEAR_1="1").json()["dispatches"][0]["dispatchId"]
    po = _purchase_order(client, "5", _day(-2))
    other, _, _ = signed_in(settings, db, tmp_path, "owner@rival.example.test", name="Rival")
    theirs = other.post("/v1/buyers", json={"name": "Own"}).json()["buyerId"]
    own = _add(other, theirs).json()["salesOrderId"]
    assert _add(other, buyer).status_code == 404
    assert [o["salesOrderId"] for o in other.get("/v1/orders").json()["items"]] == [own]
    assert other.get("/v1/procurement/orders").json()["items"] == []
    url = f"/v1/orders/{order_id}"
    calls = [
        other.get(url),
        other.delete(url),
        other.put(f"{url}/plan", json={"milestones": []}),
        other.put(f"{url}/assignee", json={"userId": None}),
        _dispatch(other, order_id, _day(-1), GEAR_1="1"),
        other.put(f"{url}/dispatches/{sent}/delivery", json={"deliveredOn": _day(-1)}),
        other.delete(f"/v1/orders/{own}/dispatches/{sent}"),
        _materials(other, order_id),
        other.put(f"/v1/orders/{own}/supplies", json={"orderIds": [po]}),
    ]
    assert [r.status_code for r in calls] == [404] * len(calls)
