"""The audit log as the Owner reads it: own workspace only, filtered, paged, Owner only."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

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
