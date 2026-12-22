"""Resolving and reopening an exception through the API (exceptions/resolution.py)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.platform.db import Database
from app.platform.models import AppUser, Case
from app.settings import Settings
from tests.u1.apihelp import extracted_case, signed_in
from tests.u1.rules.test_checks_exceptions_api import confirm_all

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    confirm_all(client, cid)
    assert client.post(f"/v1/cases/{cid}/checks").status_code == 200
    (exc,) = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    return client, db, cid, exc["exceptionId"], ws_id


def resolve(client, exception_id, outcome="buyer-accepted", note=None):
    body = {"outcome": outcome, **({"note": note} if note is not None else {})}
    return client.put(f"/v1/exceptions/{exception_id}/resolution", json=body)


def listed(client, cid):
    (exc,) = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    return exc


def test_a_new_exception_is_open_and_the_case_offers_resolution(env) -> None:
    client, _, cid, _, _ = env
    assert listed(client, cid)["status"] == "open"
    assert "resolve-exception" in client.get(f"/v1/cases/{cid}").json()["allowedActions"]


def test_resolve_records_outcome_note_who_and_when(env) -> None:
    client, db, cid, eid, ws_id = env
    r = resolve(client, eid, "invoice-corrected", "  Credit note CN-12 issued.  ")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "resolved" and body["resolutionOutcome"] == "invoice-corrected"
    assert body["resolutionNote"] == "Credit note CN-12 issued."
    assert body["resolvedBy"] and body["resolvedAt"]
    exc = listed(client, cid)
    assert (exc["status"], exc["resolutionOutcome"], exc["resolutionNote"]) == (
        "resolved",
        "invoice-corrected",
        "Credit note CN-12 issued.",
    )
    case = client.get(f"/v1/cases/{cid}").json()
    assert case["state"] == "checks-complete"  # resolving never moves the case
    assert any(
        e["kind"] == "exception" and "invoice corrected" in e["summary"] for e in case["timeline"]
    )
    with db.begin() as s:
        assert "exception-resolved" in [a.action for a in entries_for_test(s, ws_id)]


def test_resolving_again_with_the_same_answer_changes_nothing(env) -> None:
    client, db, cid, eid, ws_id = env
    first = resolve(client, eid).json()
    second = resolve(client, eid).json()
    assert first == second
    with db.begin() as s:
        assert [a.action for a in entries_for_test(s, ws_id)].count("exception-resolved") == 1


def test_a_resolution_can_be_changed(env) -> None:
    client, _, cid, eid, _ = env
    resolve(client, eid, "buyer-accepted")
    assert resolve(client, eid, "not-an-issue").json()["resolutionOutcome"] == "not-an-issue"
    assert "resolutionNote" not in listed(client, cid)


def test_reopen_returns_it_to_open_and_is_audited(env) -> None:
    client, db, cid, eid, ws_id = env
    resolve(client, eid, note="checked")
    r = client.delete(f"/v1/exceptions/{eid}/resolution")
    assert r.status_code == 200
    assert r.json() == {"exceptionId": eid, "status": "open"}
    exc = listed(client, cid)
    assert exc["status"] == "open" and "resolutionOutcome" not in exc and "resolvedBy" not in exc
    with db.begin() as s:
        assert "exception-reopened" in [a.action for a in entries_for_test(s, ws_id)]


def test_reopening_an_unresolved_exception_is_a_conflict(env) -> None:
    client, _, _, eid, _ = env
    r = client.delete(f"/v1/exceptions/{eid}/resolution")
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "not_resolved"


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"outcome": "follow-up-sent"}, "outcome"),  # set only by the send flow
        ({"outcome": "paid"}, "outcome"),
        ({"outcome": "buyer-accepted", "note": "x" * 501}, "note"),
    ],
)
def test_bad_outcomes_and_long_notes_are_refused(env, body, field) -> None:
    client, _, cid, eid, _ = env
    r = client.put(f"/v1/exceptions/{eid}/resolution", json=body)
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == [field]
    assert listed(client, cid)["status"] == "open"


@pytest.mark.parametrize("state", ["awaiting-approval", "closed"])
def test_refused_while_awaiting_approval_or_closed(env, state) -> None:
    client, db, cid, eid, ws_id = env
    with db.begin() as s:
        s.get(Case, cid).state = state
    r = resolve(client, eid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "transition_refused"
    assert "resolve-exception" not in client.get(f"/v1/cases/{cid}").json()["allowedActions"]


def test_an_accounts_executive_can_resolve(env) -> None:
    client, db, cid, eid, ws_id = env
    with db.begin() as s:
        s.execute(select(AppUser)).scalar_one().role = "accounts-executive"
    assert "resolve-exception" in client.get(f"/v1/cases/{cid}").json()["allowedActions"]
    assert resolve(client, eid).status_code == 200


def test_another_workspace_cannot_see_or_resolve_it(
    env, settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    _, _, _, eid, _ = env
    other, _, _ = signed_in(settings, migrated_db, tmp_path / "other", "owner@other.example.test")
    assert resolve(other, eid).status_code == 404
    assert other.delete(f"/v1/exceptions/{eid}/resolution").status_code == 404
    assert resolve(other, "no-such-exception").status_code == 404
