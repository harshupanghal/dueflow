"""A sheet read once a day: only when an Owner said so, once, and never for a closed workspace."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, text, update

from app.platform.models import AuditEntry, DataSource, StockList, Workspace
from app.sources import daily, fetch, service
from app.sources.links import SourceError
from tests.u1.apihelp import signed_in

pytestmark = pytest.mark.db
STOCK = b"item,unit,qty\nROD,kg,120\n"
MORNING = datetime(2027, 1, 5, 1, 0, tzinfo=UTC)  # 06:30 in India


class Sheet:
    def __init__(self) -> None:
        self.data: bytes | Exception = STOCK
        self.reads = 0

    def read(self, link: str) -> bytes:
        self.reads += 1
        if isinstance(self.data, Exception):
            raise self.data
        return self.data


@pytest.fixture()
def env(settings, migrated_db, tmp_path, monkeypatch):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    sheet = Sheet()
    monkeypatch.setattr(fetch, "read", sheet.read)
    body = {"name": "Store room", "kind": "stock", "url": "https://files.example.test/a.csv"}
    source = client.post("/v1/sources", json=body).json()["sources"][0]
    assert source["daily"] is False
    sheet.reads = 0
    return client, ws_id, db, sheet, source["sourceId"]


def _turn(client, source: str, *, on: bool = True):
    return client.put(f"/v1/sources/{source}/daily", json={"daily": on})


def _run(db, moment: datetime = MORNING) -> bool:
    return daily.read_next(db, now=lambda: moment)


def test_nothing_is_read_until_an_owner_turns_it_on_and_then_once_a_day(env) -> None:
    client, _, db, sheet, source = env
    assert _run(db) is False
    assert _turn(client, source).json()["sources"][0]["daily"] is True
    assert _run(db, MORNING - timedelta(hours=1)) is False  # 05:30 in India
    sheet.data = STOCK + b"BOLT,nos,5\n"
    assert _run(db) is True
    assert _run(db, MORNING + timedelta(hours=10)) is False
    assert sheet.reads == 1
    assert _run(db, MORNING + timedelta(days=1)) is True
    assert client.get("/v1/sources").json()["sources"][0]["lastOutcome"] == "unchanged"
    _turn(client, source, on=False)
    assert _run(db, MORNING + timedelta(days=2)) is False


def test_the_record_says_no_person_read_it_and_whose_link_it_was(env) -> None:
    client, _, db, sheet, source = env
    _turn(client, source)
    _turn(client, source)  # nothing changes, so nothing is recorded twice
    sheet.data = STOCK + b"BOLT,nos,5\n"
    _run(db)
    with db.begin() as s:
        actors = dict(
            s.execute(
                select(AuditEntry.action, AuditEntry.actor_id).where(
                    AuditEntry.occurred_at >= MORNING
                )
            ).all()
        )
        assert actors == {"stock-imported": None, "source-read": None}
        by = {x for (x,) in s.execute(select(StockList.added_by))}
        assert by == {s.execute(select(DataSource.added_by)).scalar_one()}
        switched = select(AuditEntry).where(AuditEntry.action == "source-daily-set")
        assert len(s.execute(switched).scalars().all()) == 1


@pytest.mark.parametrize(
    ("problem", "outcome"),
    [(SourceError("The link asks for a sign-in."), "failed"), (RuntimeError("x"), "imported")],
)
def test_a_failure_waits_for_tomorrow(env, problem, outcome) -> None:
    client, _, db, sheet, source = env
    _turn(client, source)
    sheet.data = problem
    assert _run(db) is True
    assert _run(db, MORNING + timedelta(minutes=1)) is False
    assert client.get("/v1/sources").json()["sources"][0]["lastOutcome"] == outcome
    sheet.data = STOCK
    assert _run(db, MORNING + timedelta(days=1)) is True


def test_one_sheet_at_a_time_and_none_of_a_closed_workspace(env) -> None:
    client, ws_id, db, sheet, source = env
    body = {"name": "Second", "kind": "stock", "url": "https://files.example.test/b.csv"}
    second = client.post("/v1/sources", json=body).json()["sources"][1]["sourceId"]
    sheet.reads = 0
    _turn(client, source)
    _turn(client, second)
    assert _run(db) and sheet.reads == 1
    with db.begin() as s:
        closed = update(Workspace).where(Workspace.workspace_id == ws_id)
        s.execute(closed.values(closed_at=MORNING))
    assert _run(db) is False


def test_a_link_removed_while_it_is_read_is_no_error(env, monkeypatch) -> None:
    client, _, db, sheet, source = env
    _turn(client, source)

    def read(link: str) -> bytes:
        client.delete(f"/v1/sources/{source}")
        return STOCK

    monkeypatch.setattr(service.fetch, "read", read)
    assert _run(db) is True
    assert client.get("/v1/sources").json() == {"sources": []}


def test_only_an_owner_of_the_workspace_turns_it_on(env, settings, tmp_path) -> None:
    _, ws_id, db, _, source = env
    clerk, _, _ = signed_in(
        settings, db, tmp_path, "clerk@acme.example.test", role="accounts-executive",
        workspace_id=ws_id,
    )  # fmt: skip
    assert _turn(clerk, source).status_code == 403
    stranger, _, _ = signed_in(settings, db, tmp_path, "x@globex.example.test", name="B")
    assert _turn(stranger, source).status_code == 404
