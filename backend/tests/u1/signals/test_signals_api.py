"""Stock counts, work lists and what they mean for customer orders, through the API."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.audit.recorder import entries_for_test
from app.platform.db import Database
from app.platform.models import StockRow
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.fulfilment.test_orders_api import TODAY, _add, _day, _dispatch, _kinds, _materials
from tests.u1.fulfilment.test_orders_api import _purchase_order as _buy

pytestmark = pytest.mark.db

STOCK = "item,unit,qty\nROD,kg,120\nBOLT,nos,5000\n"


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    buyer = client.post("/v1/buyers", json={"name": "Zenith"}).json()["buyerId"]
    return client, ws_id, db, buyer


def _import(client, kind: str, csv: str, as_of: int = -2):
    return client.post(
        f"/v1/signals/{kind}",
        data={"asOf": _day(as_of)},
        files={"file": (f"{kind}.csv", csv.encode(), "text/csv")},
    )


def _order(client, buyer: str, reference: str, due: int | None, rod: str = "") -> str:
    added = _add(client, buyer, reference, _day(due) if due is not None else "")
    assert added.status_code == 201, added.text
    order_id = added.json()["salesOrderId"]
    if rod:
        needed, available = rod.split()
        csv = f"item,description,unit,needed,available\nRod,Bright bar,kg,{needed},{available}\n"
        assert _materials(client, order_id, csv).status_code == 201
    return order_id


def _hours(client, centre: str, per_day: str | None, days: int = 7):
    body = {"centre": centre, "hoursPerDay": per_day, "daysPerWeek": days}
    return client.put("/v1/signals/hours", json=body)


def _reasons(client, order_id: str):
    return _kinds(client.get(f"/v1/orders/{order_id}").json())


def test_one_stock_count_is_shared_by_promised_date_and_the_later_order_is_short(env) -> None:
    client, ws_id, db, buyer = env
    late = _order(client, buyer, "LATE", 20, "100 100")
    early = _order(client, buyer, "EARLY", 10, "80 100")
    # Without a count each order counts its own list in full, and says it cannot tell.
    before = client.get(f"/v1/orders/{late}").json()
    assert (before["reasons"], before["unknowns"]) == ([], ["assignee", "shared-stock"])
    [rod] = client.get("/v1/signals").json()["materials"]
    assert (rod["shared"], rod["counted"], rod["setAside"], rod["short"]) == (True, None, None, "0")

    body = _import(client, "stock", STOCK)
    assert body.status_code == 201, body.text
    assert body.json()["stock"] == {
        "asOf": _day(-2),
        "ageDays": 2,
        "fileName": "stock.csv",
        "rowCount": 2,
    }
    [rod] = body.json()["materials"]
    assert (rod["item"], rod["description"], rod["unit"]) == ("Rod", "Bright bar", "kg")
    assert (rod["counted"], rod["needed"], rod["inHand"], rod["short"]) == ("120", "180", "120", "60")  # fmt: skip
    assert [(o["reference"], o["short"], o["status"]) for o in rod["orders"]] == [
        ("EARLY", "0", "ready"),
        ("LATE", "60", "short"),
    ]
    assert _reasons(client, early) == []
    assert _reasons(client, late) == [("material-short", "Rod", None, "60")]
    shown = client.get(f"/v1/orders/{late}").json()["materials"]["items"][0]
    assert (shown["available"], shown["counted"], shown["shared"]) == ("40", "120", False)

    # Once its material is recorded as ready, an order keeps its share and is no longer waiting.
    ready = {"dueOn": _day(20), "milestones": [{"kind": "material-ready", "doneOn": _day(-1)}]}
    assert client.put(f"/v1/orders/{late}/plan", json=ready).status_code == 200
    [rod] = client.get("/v1/signals").json()["materials"]
    assert (rod["setAside"], rod["needed"], rod["short"]) == ("100", "80", "60")
    assert _reasons(client, late) == []
    assert _reasons(client, early) == [("material-short", "Rod", None, "60")]
    with db.begin() as s:
        assert "stock-imported" in {e.action for e in entries_for_test(s, ws_id)}


def test_material_an_order_used_before_the_count_is_not_taken_from_it_again(env) -> None:
    client, _, _, buyer = env
    done = _order(client, buyer, "DONE", 5, "100 100")
    _order(client, buyer, "OPEN", 20, "120 0")
    _import(client, "stock", STOCK)
    _dispatch(client, done, _day(-3), GEAR_1="40", GEAR_2="10")
    [rod] = client.get("/v1/signals").json()["materials"]
    assert (rod["setAside"], rod["short"], len(rod["orders"])) == ("100", "0", 1)
    made = {"dueOn": _day(20), "milestones": [{"kind": "production-done", "doneOn": _day(-1)}]}
    again = _order(client, buyer, "MADE", 20, "100 100")
    assert client.put(f"/v1/orders/{again}/plan", json=made).status_code == 200
    [rod] = client.get("/v1/signals").json()["materials"]
    assert rod["short"] == "100"  # used only after the count, so it still comes out of it


def test_one_purchase_order_is_not_counted_in_full_by_both_orders_waiting_for_it(env) -> None:
    client, _, _, buyer = env
    first = _order(client, buyer, "A", 30, "40 0")
    second = _order(client, buyer, "B", 40, "40 0")
    po = _buy(client, "10", _day(-5))  # 50 kg
    [rod] = client.get("/v1/signals").json()["materials"]
    assert [(n["reference"], n["quantity"]) for n in rod["notLinked"]] == [("PO-1", "50")]
    for order_id in (first, second):
        client.put(f"/v1/orders/{order_id}/supplies", json={"orderIds": [po]})
    assert _reasons(client, first) == []
    assert _reasons(client, second) == [("material-short", "Rod", None, "30")]
    [rod] = client.get("/v1/signals").json()["materials"]
    assert (rod["coming"], rod["short"], rod["notLinked"]) == ("50", "30", [])


def test_work_promised_by_a_date_against_the_hours_of_each_centre(env) -> None:
    client, ws_id, db, buyer = env
    first = _order(client, buyer, "A", 2)
    second = _order(client, buyer, "B", 4)
    _order(client, buyer, "C", None)
    other = client.post("/v1/buyers", json={"name": "Orbit"}).json()["buyerId"]
    _order(client, other, "A", 9)
    csv = (
        "order,buyer,machine,hours\nA,zenith,CNC,16\nB,,cnc,30\nC,,CNC,7\nA,,Paint,1\n"
        "X-9,,Paint,3\nB,,Paint,2\nC,,Paint,0\n"
    )
    body = _import(client, "work", csv, as_of=0).json()
    assert body["work"]["rowCount"] == 7
    cnc, paint = body["centres"]
    assert (cnc["name"], cnc["hoursPerDay"], cnc["undatedHours"]) == ("CNC", None, "7")
    assert [(o["reference"], o["promisedHours"], o["short"]) for o in cnc["orders"]] == [
        ("A", "16", None),
        ("B", "46", None),
    ]
    assert paint["undatedHours"] == "0"
    assert body["unknowns"]["unmatchedWork"] == [
        {"fileRow": 5, "order": "A", "buyer": None, "centre": "Paint", "hours": "1", "problem": "several-orders"},  # noqa: E501
        {"fileRow": 6, "order": "X-9", "buyer": None, "centre": "Paint", "hours": "3", "problem": "no-order"},  # noqa: E501
    ]  # fmt: skip
    assert [o["buyerName"] for o in body["unknowns"]["noWork"]] == ["Orbit"]
    assert len(body["unknowns"]["noMaterialList"]) == 4
    assert _reasons(client, second) == []

    cnc = _hours(client, " cnc ", "10").json()["centres"][0]
    assert (cnc["hoursPerDay"], cnc["daysPerWeek"]) == ("10", 7)
    assert [(o["availableHours"], o["short"]) for o in cnc["orders"]] == [("20", "0"), ("40", "6")]
    assert _reasons(client, first) == []
    assert _reasons(client, second) == [("capacity-short", "CNC", None, "6")]

    # Work of an order whose production is recorded as finished no longer loads the centre.
    made = {"dueOn": _day(2), "milestones": [{"kind": "production-done", "doneOn": _day(0)}]}
    client.put(f"/v1/orders/{first}/plan", json=made)
    assert _reasons(client, second) == []
    assert _hours(client, "CNC", None).json()["centres"][0]["hoursPerDay"] is None
    assert _hours(client, "CNC", None).status_code == 200
    with db.begin() as s:
        actions = {e.action for e in entries_for_test(s, ws_id)}
    assert {"work-imported", "work-hours-set"} <= actions


def test_the_last_import_counts_and_the_earlier_one_is_kept(env) -> None:
    client, _, db, buyer = env
    _order(client, buyer, "A", 10, "80 0")
    _import(client, "stock", STOCK, as_of=0)
    body = _import(client, "stock", "item,unit,store,qty\nROD,kg,A,30\nrod,kg,B,20\n", as_of=-1)
    [rod] = body.json()["materials"]
    assert (rod["counted"], rod["short"]) == ("50", "30")
    with db.begin() as s:
        assert len(list(s.execute(select(StockRow)).scalars())) == 4


def test_nothing_imported_yet(env) -> None:
    client, _, _, _ = env
    assert client.get("/v1/signals").json() == {
        "today": TODAY.isoformat(),
        "stock": None,
        "work": None,
        "materials": [],
        "centres": [],
        "unknowns": {"noMaterialList": [], "noWork": [], "unmatchedWork": []},
    }


def test_the_number_of_queries_does_not_grow_with_orders(env) -> None:
    client, _, db, buyer = env
    _import(client, "stock", STOCK)
    _import(client, "work", "order,machine,hours\nA,CNC,1\nB,CNC,1\n")
    seen: list[str] = []
    listener = lambda *args: seen.append(args[2])  # noqa: E731
    counts = set()
    for reference in "ABC":
        _order(client, buyer, reference, 5, "10 0")
        seen.clear()
        event.listen(db.engine, "before_cursor_execute", listener)
        client.get("/v1/signals")
        event.remove(db.engine, "before_cursor_execute", listener)
        counts.add(len(seen))
    assert len(counts) == 1


def test_what_cannot_be_right_is_refused(env) -> None:
    client, _, _, _ = env
    assert _import(client, "stock", STOCK, as_of=1).status_code == 422
    refused = _import(client, "stock", "item,qty\nROD,-3\n")
    assert refused.json()["error"]["details"]["fields"] == ["file"]
    assert _import(client, "work", "order,hours\nA,3\n").status_code == 422
    for per_day in ("0", "-1", "all", "10001"):
        assert _hours(client, "CNC", per_day).status_code == 422
    assert _hours(client, "CNC", "8", days=8).status_code == 422
    assert _hours(client, " ", "8").status_code == 422


def test_another_workspace_shares_no_stock_work_or_hours(env, settings, tmp_path) -> None:
    client, _, db, buyer = env
    _order(client, buyer, "A", 5, "10 0")
    _import(client, "stock", STOCK)
    _import(client, "work", "order,machine,hours\nA,CNC,99\n", as_of=0)
    _hours(client, "CNC", "1")
    other, _, _ = signed_in(settings, db, tmp_path, "owner@rival.example.test", name="Rival")
    theirs = other.post("/v1/buyers", json={"name": "Zenith"}).json()["buyerId"]
    order_id = _order(other, theirs, "A", 5, "10 0")
    body = other.get("/v1/signals").json()
    assert (body["stock"], body["work"], body["centres"]) == (None, None, [])
    assert _reasons(other, order_id) == [("material-short", "Rod", None, "10")]
    _hours(other, "CNC", "24")
    assert client.get("/v1/signals").json()["centres"][0]["hoursPerDay"] == "1"
