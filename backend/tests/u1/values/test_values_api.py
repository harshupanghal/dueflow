"""Step 16: value review routes on the real database."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import Case, ValueChange
from app.settings import Settings
from tests.u1.apihelp import extracted_case, new_case, recorded_responses, signed_in

pytestmark = pytest.mark.db

PO_QTY, INV_QTY = "po.line.L1.quantity", "invoice.line.L1.quantity"


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db, settings


def values(client, case_id):
    return {v["fieldKey"]: v for v in client.get(f"/v1/cases/{case_id}/values").json()["items"]}


def put(client, case_id, key, action, version, value=None):
    body = {"action": action, "valueVersion": version}
    if value is not None:
        body["value"] = value
    return client.put(f"/v1/cases/{case_id}/values/{key}", json=body)


def test_list_shows_source_confidence_and_status(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    listed = client.get(f"/v1/cases/{case['caseId']}/values").json()
    assert listed["schemaVersion"] == "1" and len(listed["items"]) == 4
    qty = values(client, case["caseId"])[PO_QTY]
    assert (
        qty["status"] == "unconfirmed"
        and qty["currentValue"] == "100"
        and qty["proposedValue"] == "100"
    )
    assert qty["confidence"] == 0.96 and qty["moneyAffecting"] is True and qty["valueVersion"] == 1
    assert qty["source"]["page"] == 1 and qty["source"]["quotedText"] == "Quantity: 100 units"
    assert client.get("/v1/cases/nope/values").status_code == 404


def test_confirm_all_quantities_makes_the_case_ready_for_checks(env) -> None:
    client, ws_id, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    state = lambda: client.get(f"/v1/cases/{cid}").json()  # noqa: E731
    before = state()["contentVersion"]
    r = put(client, cid, PO_QTY, "confirm", 1)
    assert (
        r.status_code == 200 and r.json()["status"] == "confirmed" and r.json()["valueVersion"] == 2
    )
    assert state()["state"] == "values-review" and state()["contentVersion"] == before + 1
    assert put(client, cid, INV_QTY, "confirm", 1).status_code == 200
    assert state()["state"] == "ready-for-checks"
    with db.begin() as s:
        assert len(s.execute(select(ValueChange)).scalars().all()) == 2
        actions = [e.action for e in entries_for_test(s, ws_id)]
        assert actions.count("value-confirmed") == 2 and "state-changed" in actions


def test_correct_keeps_the_original_and_canonicalises(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    r = put(client, case["caseId"], INV_QTY, "correct", 1, "100.500")
    body = r.json()
    assert r.status_code == 200 and (
        body["status"],
        body["currentValue"],
        body["originalValue"],
    ) == ("corrected", "100.5", "120")
    with db.begin() as s:
        change = s.execute(select(ValueChange)).scalar_one()
        assert (change.action, change.previous_value, change.new_value) == (
            "correct",
            "120",
            "100.5",
        )


def test_confirm_twice_is_idempotent_even_with_an_old_version(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    first = put(client, case["caseId"], PO_QTY, "confirm", 1).json()
    again = put(client, case["caseId"], PO_QTY, "confirm", 1)
    assert again.status_code == 200 and again.json() == first
    with db.begin() as s:
        assert len(s.execute(select(ValueChange)).scalars().all()) == 1


def test_stale_value_version_is_409_with_the_current_value(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    put(client, case["caseId"], INV_QTY, "correct", 1, "110")
    r = put(client, case["caseId"], INV_QTY, "correct", 1, "130")
    err = r.json()["error"]
    assert r.status_code == 409 and err["code"] == "version_conflict"
    assert (
        err["details"]["currentVersion"] == 2
        and err["details"]["currentValue"]["currentValue"] == "110"
    )
    unconf = put(client, case["caseId"], PO_QTY, "confirm", 7)
    assert unconf.status_code == 409


def test_enter_for_an_unresolved_value(env) -> None:
    client, _, db, settings = env
    responses = json.loads(json.dumps(recorded_responses()))
    responses["po"]["values"] = [responses["po"]["values"][0]]
    responses["po"]["unresolved"] = ["line.L1.quantity"]
    case = extracted_case(client, db, settings, responses=responses)
    cid = case["caseId"]
    v = values(client, cid)[PO_QTY]
    assert v["status"] == "unresolved" and v["currentValue"] is None and "source" not in v
    assert put(client, cid, PO_QTY, "confirm", v["valueVersion"]).status_code == 422
    r = put(client, cid, PO_QTY, "enter", v["valueVersion"], "100")
    assert r.status_code == 200 and (
        r.json()["status"],
        r.json()["currentValue"],
        r.json()["originalValue"],
    ) == ("corrected", "100", None)
    assert (
        put(client, cid, PO_QTY, "enter", 2, "99").status_code == 422
    )  # a value exists: use correct


def test_first_manual_entry_moves_documents_ready_to_values_review(env) -> None:
    client, _, db, _ = env
    case = new_case(client)
    from tests.u1.apihelp import PO_LINES, build_pdf

    client.post(
        f"/v1/cases/{case['caseId']}/documents",
        files=[("files", ("po.pdf", build_pdf(PO_LINES), "application/pdf"))],
        data={"documentType": "po"},
    )
    assert client.get(f"/v1/cases/{case['caseId']}").json()["state"] == "documents-ready"
    r = put(client, case["caseId"], PO_QTY, "enter", 0, "100")
    assert r.status_code == 200 and r.json()["valueVersion"] == 1
    assert client.get(f"/v1/cases/{case['caseId']}").json()["state"] == "values-review"
    assert (
        put(client, case["caseId"], INV_QTY, "enter", 3, "100").status_code == 422
    )  # a new value starts at 0


@pytest.mark.parametrize("bad", ["", "abc", "-5", "1e3", "1234567890123", "1.2345"])
def test_invalid_quantity_text_is_422_and_changes_nothing(env, bad) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    version = client.get(f"/v1/cases/{case['caseId']}").json()["contentVersion"]
    r = put(client, case["caseId"], INV_QTY, "correct", 1, bad)
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == ["value"]
    assert client.get(f"/v1/cases/{case['caseId']}").json()["contentVersion"] == version


def test_unknown_field_action_and_missing_rows(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    assert put(client, cid, "grandTotal", "confirm", 1).status_code == 404
    assert put(client, cid, PO_QTY, "delete", 1).status_code == 422
    assert put(client, cid, "po.line.L9.quantity", "confirm", 1).status_code == 404
    assert put(client, cid, "po.line.L9.quantity", "correct", 1, "5").status_code == 404
    assert put(client, cid, PO_QTY, "correct", 1).status_code == 422  # no value given
    assert put(client, "nope", PO_QTY, "confirm", 1).status_code == 404
    assert (
        client.put(f"/v1/cases/{cid}/values/{PO_QTY}", json={"action": "confirm"}).status_code
        == 422
    )


def test_change_after_checks_makes_them_stale_and_is_refused_while_a_send_is_pending(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    put(client, cid, PO_QTY, "confirm", 1)
    put(client, cid, INV_QTY, "confirm", 1)
    with db.begin() as s:
        c = s.get(Case, cid)
        c.state, c.send_marker = "awaiting-approval", "pending"
        c.send_marker_approval_id, c.send_marker_set_at = (
            "00000000-0000-0000-0000-000000000000",
            utc_now(),
        )
    r = put(client, cid, INV_QTY, "correct", 2, "100")
    assert r.status_code == 409 and r.json()["error"]["code"] == "transition_refused"
    assert values(client, cid)[INV_QTY]["currentValue"] == "120"  # nothing was changed


def test_other_workspace_cannot_touch_values(env, settings, migrated_db, tmp_path) -> None:
    client, _, db, _ = env
    case = extracted_case(client, db, settings)
    other, _, _ = signed_in(settings, db, tmp_path, "intruder@globex.example.test", "Intruder")
    assert other.get(f"/v1/cases/{case['caseId']}/values").status_code == 404
    assert put(other, case["caseId"], PO_QTY, "confirm", 1).status_code == 404
