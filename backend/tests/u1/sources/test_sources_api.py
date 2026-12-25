"""Linked sheets through the API: added, read again, taken off, and kept apart."""

from __future__ import annotations

import pytest
from sqlalchemy import select, text

from app.platform.models import AuditEntry, StockList
from app.sources import fetch
from app.sources.links import SourceError
from tests.u1.apihelp import signed_in

pytestmark = pytest.mark.db
LINK = "https://docs.google.com/spreadsheets/d/private-key-1/edit"
STOCK = b"item,unit,qty\nROD,kg,120\n"


class Sheet:
    def __init__(self) -> None:
        self.data: bytes | SourceError = STOCK

    def read(self, link: str) -> bytes:
        assert link == LINK
        if isinstance(self.data, SourceError):
            raise self.data
        return self.data


@pytest.fixture()
def env(settings, migrated_db, tmp_path, monkeypatch):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    sheet = Sheet()
    monkeypatch.setattr(fetch, "read", sheet.read)
    return client, ws_id, db, sheet


def _add(client, kind: str = "stock", name: str = "Store room", link: str = LINK):
    return client.post("/v1/sources", json={"name": name, "kind": kind, "url": link})


def _lists(db) -> int:
    with db.begin() as s:
        return len(s.execute(select(StockList)).scalars().all())


def test_a_linked_sheet_is_imported_and_its_link_is_never_shown_again(env) -> None:
    client, _, db, _ = env
    added = _add(client)
    assert added.status_code == 201, added.text
    [source] = added.json()["sources"]
    assert (source["name"], source["kind"], source["host"], source["lastOutcome"]) == (
        "Store room",
        "stock",
        "docs.google.com",
        "imported",
    )
    assert "private-key-1" not in added.text + client.get("/v1/sources").text
    stock = client.get("/v1/signals").json()["stock"]
    assert (stock["fileName"], stock["rowCount"], stock["ageDays"]) == ("Store room", 1, 0)


def test_reading_again_imports_only_what_changed(env) -> None:
    client, _, db, sheet = env
    source = _add(client).json()["sources"][0]["sourceId"]
    again = client.post(f"/v1/sources/{source}/read").json()["sources"][0]
    assert again["lastOutcome"] == "unchanged" and _lists(db) == 1
    sheet.data = STOCK + b"BOLT,nos,5\n"
    assert client.post(f"/v1/sources/{source}/read").json()["sources"][0]["lastOutcome"] == (
        "imported"
    )
    assert client.get("/v1/signals").json()["stock"]["rowCount"] == 2
    # A file imported by hand in between counts; asking for the sheet again brings it back.
    client.post(
        "/v1/signals/stock",
        data={"asOf": "2026-12-01"},
        files={"file": ("hand.csv", STOCK, "text/csv")},
    )
    assert client.post(f"/v1/sources/{source}/read").json()["sources"][0]["lastOutcome"] == (
        "imported"
    )
    assert client.get("/v1/signals").json()["stock"]["fileName"] == "Store room"


def test_a_failed_reading_says_why_and_changes_nothing(env) -> None:
    client, _, db, sheet = env
    source = _add(client).json()["sources"][0]["sourceId"]
    sheet.data = SourceError("The link asks for a sign-in.")
    failed = client.post(f"/v1/sources/{source}/read").json()["sources"][0]
    assert (failed["lastOutcome"], failed["lastDetail"]) == (
        "failed",
        "The link asks for a sign-in.",
    )
    sheet.data = b"item,unit,qty\nROD,kg,many\n"
    failed = client.post(f"/v1/sources/{source}/read").json()["sources"][0]
    assert failed["lastOutcome"] == "failed" and "2" in failed["lastDetail"]
    assert _lists(db) == 1
    sheet.data = STOCK
    fine = client.post(f"/v1/sources/{source}/read").json()["sources"][0]
    assert (fine["lastOutcome"], fine["lastDetail"]) == ("unchanged", None)
    with db.begin() as s:
        outcomes = s.execute(
            select(AuditEntry.outcome).where(AuditEntry.action == "source-read")
        ).scalars()
        assert sorted(outcomes) == ["failed", "failed", "success"]


def test_a_sheet_that_cannot_be_read_is_not_added(env) -> None:
    client, _, db, sheet = env
    sheet.data = SourceError("That web address was not found.")
    refused = _add(client)
    assert refused.status_code == 422
    assert refused.json()["error"]["details"] == {"fields": ["url"]}
    sheet.data = b"nothing,useful\n1,2\n"
    assert _add(client).json()["error"]["details"] == {"fields": ["url"]}
    sheet.data = b"order no,work centre,hours\nPO-1,Lathe,5\n"
    assert _add(client, kind="work").status_code == 201
    assert _add(client, name=" ").status_code == 422
    assert _lists(db) == 0


def test_only_an_owner_links_and_unlinks_and_what_was_imported_stays(
    env, settings, tmp_path
) -> None:
    client, ws_id, db, _ = env
    source = _add(client).json()["sources"][0]["sourceId"]
    clerk, _, _ = signed_in(
        settings, db, tmp_path, "clerk@acme.example.test", role="accounts-executive",
        workspace_id=ws_id,
    )  # fmt: skip
    assert _add(clerk).status_code == 403
    assert clerk.delete(f"/v1/sources/{source}").status_code == 403
    assert clerk.post(f"/v1/sources/{source}/read").status_code == 200
    stranger, _, _ = signed_in(settings, db, tmp_path, "x@globex.example.test", name="B")
    assert stranger.get("/v1/sources").json() == {"sources": []}
    assert stranger.post(f"/v1/sources/{source}/read").status_code == 404
    assert stranger.delete(f"/v1/sources/{source}").status_code == 404
    assert client.delete(f"/v1/sources/{source}").json() == {"sources": []}
    assert client.get("/v1/signals").json()["stock"]["rowCount"] == 1


def test_there_is_a_limit_to_sources_and_to_readings(env, monkeypatch) -> None:
    from app.sources import service

    client, *_ = env
    monkeypatch.setattr(service, "MOST", 1)
    source = _add(client).json()["sources"][0]["sourceId"]
    assert _add(client, name="Second").status_code == 409
    monkeypatch.setattr(service, "READS_PER_HOUR", 2)
    assert client.post(f"/v1/sources/{source}/read").status_code == 429
