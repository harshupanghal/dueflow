"""Steps 8 and 17 through the API: run checks, read the run, read exceptions with cited statements."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.platform.db import Database
from app.platform.models import ConfirmedValue, ExplanationStatement
from app.settings import Settings
from tests.u1.apihelp import extracted_case, new_case, recorded_responses, signed_in

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db, settings


def confirm_all(client, cid):
    for key in ("po.line.L1.quantity", "invoice.line.L1.quantity"):
        assert (
            client.put(
                f"/v1/cases/{cid}/values/{key}", json={"action": "confirm", "valueVersion": 1}
            ).status_code
            == 200
        )


def test_checks_blocked_until_everything_is_confirmed(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    r = client.post(f"/v1/cases/{case['caseId']}/checks")
    assert r.status_code == 409 and r.json()["error"]["code"] in {
        "transition_refused",
        "checks_blocked",
    }
    assert client.get(f"/v1/cases/{case['caseId']}/checks").status_code == 404


def test_blocked_list_names_the_unconfirmed_fields(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    client.put(
        f"/v1/cases/{cid}/values/po.line.L1.quantity", json={"action": "confirm", "valueVersion": 1}
    )
    from app.platform.models import Case

    with db.begin() as s:
        s.get(
            Case, cid
        ).state = "ready-for-checks"  # a state in which the check is allowed to start
    r = client.post(f"/v1/cases/{cid}/checks")
    assert r.status_code == 409 and r.json()["error"]["code"] == "checks_blocked"
    assert r.json()["error"]["details"]["unconfirmedFields"] == ["invoice.line.L1.quantity"]


def test_quantity_mismatch_gives_one_fail_with_difference_20_and_one_cited_exception(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    confirm_all(client, cid)
    r = client.post(f"/v1/cases/{cid}/checks")
    assert r.status_code == 200
    run = r.json()
    (result,) = [r for r in run["results"] if r["ruleId"] == "PO_INVOICE_QUANTITY"]
    assert (
        result["ruleId"] == "PO_INVOICE_QUANTITY"
        and result["outcome"] == "fail"
        and result["lineRef"] == "L1"
    )
    assert result["comparedValues"]["difference"] == "20" and run["stale"] is False
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "checks-complete"
    assert client.get(f"/v1/cases/{cid}/checks").json()["checkRunId"] == run["checkRunId"]
    (exc,) = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    assert exc["outcome"] == "fail" and exc["stale"] is False
    (statement,) = exc["statements"]
    assert "100" in statement["text"] and "120" in statement["text"]
    assert {s["quotedText"] for s in statement["sources"]} == {
        "Quantity: 100 units",
        "Quantity: 120 units",
    }
    assert all(s["page"] == 1 and s["documentId"] for s in statement["sources"])
    assert "buyer-receipt-status" in exc["notVerified"]
    assert exc["category"] == "quantity-mismatch" and exc["severity"] == "high"
    assert exc["uncertainty"] == "confirmed" and exc["status"] == "open"
    assert exc["likelyOwner"] == "Buyer's AP / procurement team"
    assert "resolutionOutcome" not in exc


def test_matching_quantities_pass_and_make_no_exception(env) -> None:
    client, _, db, settings = env
    responses = json.loads(json.dumps(recorded_responses()))
    responses["invoice"]["values"][1].update(rawValue="100", quotedText="Quantity: 120 units")
    case = extracted_case(client, db, settings, responses=responses)
    cid = case["caseId"]
    # the invoice text says 120, so the quote check stores the value as unresolved: enter it by hand
    a = client.put(
        f"/v1/cases/{cid}/values/invoice.line.L1.quantity",
        json={"action": "enter", "value": "100", "valueVersion": 1},
    )
    b = client.put(
        f"/v1/cases/{cid}/values/po.line.L1.quantity", json={"action": "confirm", "valueVersion": 1}
    )
    assert (a.status_code, b.status_code) == (200, 200), (a.text, b.text)
    response = client.post(f"/v1/cases/{cid}/checks")
    assert response.status_code == 200, response.text
    run = response.json()
    assert {r["outcome"] for r in run["results"]} == {"pass"}
    assert client.get(f"/v1/cases/{cid}/exceptions").json()["items"] == []


def test_hand_typed_value_gives_an_unknown_not_a_cited_statement(env) -> None:
    client, _, db, settings = env
    responses = json.loads(json.dumps(recorded_responses()))
    responses["po"]["values"] = [responses["po"]["values"][0]]
    responses["po"]["unresolved"] = ["line.L1.quantity"]
    case = extracted_case(client, db, settings, responses=responses)
    cid = case["caseId"]
    client.put(
        f"/v1/cases/{cid}/values/po.line.L1.quantity",
        json={"action": "enter", "value": "100", "valueVersion": 1},
    )
    client.put(
        f"/v1/cases/{cid}/values/invoice.line.L1.quantity",
        json={"action": "confirm", "valueVersion": 1},
    )
    assert client.post(f"/v1/cases/{cid}/checks").status_code == 200
    (exc,) = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    assert exc["statements"] == [] and exc["unknowns"]
    with db.begin() as s:
        assert s.execute(select(ExplanationStatement)).scalars().all() == []


def test_changing_a_value_marks_the_run_and_exceptions_stale(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    confirm_all(client, cid)
    client.post(f"/v1/cases/{cid}/checks")
    r = client.put(
        f"/v1/cases/{cid}/values/invoice.line.L1.quantity",
        json={"action": "correct", "value": "100", "valueVersion": 2},
    )
    assert r.status_code == 200
    assert client.get(f"/v1/cases/{cid}/checks").json()["stale"] is True
    assert client.get(f"/v1/cases/{cid}/exceptions").json()["items"][0]["stale"] is True
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "ready-for-checks"


def test_checks_are_deterministic_for_the_same_inputs(env) -> None:
    client, _, db, settings = env
    case = extracted_case(client, db, settings)
    cid = case["caseId"]
    confirm_all(client, cid)
    first = client.post(f"/v1/cases/{cid}/checks").json()
    client.put(
        f"/v1/cases/{cid}/values/po.line.L1.quantity",
        json={"action": "correct", "value": "100", "valueVersion": 2},
    )
    second = client.post(f"/v1/cases/{cid}/checks").json()
    assert first["results"] == second["results"]


def test_other_workspace_and_unknown_case(env, settings, migrated_db, tmp_path) -> None:
    client, _, db, _ = env
    case = new_case(client)
    other, _, _ = signed_in(settings, db, tmp_path, "intruder@globex.example.test", "Intruder")
    for method, path in (("post", "checks"), ("get", "checks"), ("get", "exceptions")):
        assert getattr(other, method)(f"/v1/cases/{case['caseId']}/{path}").status_code == 404
        assert getattr(client, method)(f"/v1/cases/nope/{path}").status_code == 404
    _ = ConfirmedValue
