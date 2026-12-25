"""The audit log as the Owner reads it: own workspace only, filtered, paged, Owner only."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from app.audit import subjects
from app.audit.areas import AREA_OF, AREAS, actions_in
from app.audit.recorder import AUDIT_ACTIONS
from app.platform.context import WorkspaceContext
from app.platform.db import Database
from app.settings import Settings
from tests.u1.apihelp import new_case, signed_in


@pytest.fixture
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, db, settings, tmp_path


def read(client, **params: str):
    return client.get("/v1/audit-log", params=params)


def test_newest_first_with_filters(env) -> None:
    client, _, _, _ = env
    cid = new_case(client)["caseId"]
    items = read(client).json()["items"]
    assert items[0]["action"] == "case-created" and items[0]["caseId"] == cid
    assert [i["time"] for i in items] == sorted((i["time"] for i in items), reverse=True)
    assert {i["action"] for i in read(client, action="case-created").json()["items"]} == {
        "case-created"
    }
    assert {i["caseId"] for i in read(client, caseId=cid).json()["items"]} == {cid}
    assert read(client, actorId="nobody").json()["items"] == []


def test_pages_without_repeats_or_gaps(env, monkeypatch) -> None:
    client, _, _, _ = env
    new_case(client)
    everything = read(client).json()["items"]
    monkeypatch.setattr("app.audit.log.PAGE_SIZE", 2)
    seen, cursor = [], ""
    while True:
        page = read(client, **({"cursor": cursor} if cursor else {})).json()
        seen += page["items"]
        cursor = page["nextCursor"]
        if not cursor:
            break
    assert seen == everything and len(seen) > 2
    assert read(client, cursor="not-a-cursor").status_code == 422


def test_another_workspace_sees_none_of_it(env) -> None:
    client, db, settings, tmp_path = env
    cid = new_case(client)["caseId"]
    other, _, _ = signed_in(settings, db, tmp_path, "o@other.example.test", "Other")
    assert read(other, caseId=cid).json()["items"] == []
    assert cid not in str(read(other).json())


def test_only_the_owner_may_read_it_and_a_refusal_is_recorded(env) -> None:
    client, db, _, _ = env
    with db.begin() as s:
        s.execute(text("update app_user set role = 'accounts-executive'"))
    assert read(client).status_code == 403
    with db.begin() as s:
        refused = s.execute(
            text("select count(*) from audit_entry where action = 'authorization-refused'")
        ).scalar_one()
    assert refused == 1


def test_signed_out_is_refused(env) -> None:
    client, _, _, _ = env
    client.cookies.clear()
    assert read(client).status_code == 401


def _entry(client, action: str) -> dict:
    [found] = read(client, action=action).json()["items"]
    return found


def test_every_action_belongs_to_one_area() -> None:
    assert set(AREA_OF) == AUDIT_ACTIONS
    assert sum(len(actions_in(a)) for a in AREAS) == len(AUDIT_ACTIONS)


def test_an_entry_names_the_person_and_the_record_of_any_module(env) -> None:
    client, _, _, _ = env
    client.patch("/v1/me", json={"name": "Asha Rao"})
    case = new_case(client)
    purchase = client.post("/v1/procurement/purchases", json={"title": "Bright bars"}).json()
    csv = b"item,unit,qty,rate\nROD,kg,10,62\n"
    added = client.post(
        f"/v1/procurement/purchases/{purchase['purchaseId']}/quotations",
        data={"vendorName": "Steel Mart", "reference": "Q-7", "quotedOn": "2026-12-01"},
        files={"file": ("q.csv", csv, "text/csv")},
    )
    assert added.status_code == 201, added.text
    created = _entry(client, "case-created")
    assert (created["actorName"], created["area"]) == ("Asha Rao", "cases")
    assert created["subject"] == {
        "name": case["caseNumber"],
        "kind": "case",
        "id": case["caseId"],
    }
    # A quotation has no page of its own: it is named, and shown on its purchase.
    assert _entry(client, "quotation-added")["subject"] == {
        "name": "Q-7",
        "kind": "purchase",
        "id": purchase["purchaseId"],
    }
    areas = {i["area"] for i in read(client, area="procurement").json()["items"]}
    assert areas == {"procurement"}
    assert read(client, area="everything").status_code == 422
    assert [p["name"] for p in read(client).json()["people"]] == ["Asha Rao"]


def test_what_is_gone_has_no_name_and_the_entry_stays(env) -> None:
    client, db, _, _ = env
    new_case(client)
    with db.begin() as s:
        s.execute(text("delete from timeline_event"))
        s.execute(text('delete from "case"'))
    entry = _entry(client, "case-created")
    assert entry["subject"] is None and entry["caseId"]


def test_every_kind_can_be_looked_up_and_only_in_its_own_workspace(env) -> None:
    client, db, _, _ = env
    ctx = WorkspaceContext("another", "u", "owner", "r")
    buyer = client.post("/v1/buyers", json={"name": "Zenith"}).json()["buyerId"]
    with db.begin() as s:
        for kind in subjects._KINDS:
            assert subjects._look_up(s, ctx, kind, {buyer}) == {}
