"""FR8.5: a person pairs lines numbered differently; checks use only that pairing."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from app.rules.matching import Match, apply
from app.values.readiness import ValueState, assess
from tests.u1.apihelp import (
    INVOICE_LINES,
    PO_LINES,
    build_pdf,
    new_case,
    signed_in,
)


def _states(*keys: str) -> list[ValueState]:
    return [ValueState(k, money_affecting=True, status="corrected") for k in keys]


def test_renaming_keeps_the_printed_key_and_blocks_a_collision() -> None:
    values = {
        "po.line.1.quantity": "100",
        "invoice.line.A.quantity": "120",
        "invoice.line.1.quantity": "5",
    }
    mapped = apply(values, [Match("1", "A", None, "confirmed")])
    assert mapped.values["invoice.line.1.quantity"] == "120"
    assert mapped.original("invoice.line.1.quantity") == "invoice.line.A.quantity"
    assert mapped.values["invoice.line.1 (unmatched).quantity"] == "5"


def test_readiness_follows_the_decisions() -> None:
    states = _states("po.line.1.quantity", "invoice.line.A.quantity")
    assert assess(states).unmatched == ["1", "A"]
    assert assess(states, [Match("1", "A", None, "confirmed")]).ready
    assert assess(states, [Match("1", None, None, "no-match")]).ready


def test_blank_placeholder_lines_are_retired_only_by_a_decision() -> None:
    states = _states("po.line.1.quantity", "invoice.line.A.quantity") + [
        ValueState("invoice.line.1.quantity", money_affecting=True, status="unresolved"),
        ValueState("po.line.A.quantity", money_affecting=True, status="unresolved"),
    ]
    assert assess(states).unconfirmed == ["invoice.line.1.quantity", "po.line.A.quantity"]
    assert assess(states, [Match("1", "A", None, "confirmed")]).ready


@pytest.mark.db
def test_match_through_the_api(settings, migrated_db, tmp_path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    case_id = new_case(client)["caseId"]
    base = f"/v1/cases/{case_id}"
    for name, lines, kind in (("po.pdf", PO_LINES, "po"), ("inv.pdf", INVOICE_LINES, "invoice")):
        files = [("files", (name, build_pdf(lines), "application/pdf"))]
        client.post(f"{base}/documents", files=files, data={"documentType": kind})
    for key, value in (
        ("po.line.1.quantity", "100"),
        ("invoice.line.A.quantity", "120"),
        ("delivery.line.D1.deliveredQuantity", "100"),
    ):
        entered = client.put(
            f"{base}/values/{key}",
            json={"action": "enter", "value": value, "valueVersion": 0},
        )
        assert entered.status_code == 200, entered.text
    assert client.post(f"{base}/checks").status_code == 409

    url = f"{base}/line-matches"
    listed = client.get(url).json()
    assert listed["poLines"] == [{"lineRef": "1", "description": "quantity 100"}]
    body = {
        "poLineRef": "1",
        "invoiceLineRef": "A",
        "deliveryLineRef": "D1",
        "status": "confirmed",
        "matchVersion": 0,
    }
    for wrong in (
        {"poLineRef": "9"},
        {"invoiceLineRef": "Z"},
        {"invoiceLineRef": None},
        {"status": "no-match"},
    ):
        assert client.put(url, json={**body, **wrong}).status_code == 422
    assert client.put(url, json=body).json()["matchVersion"] == 1
    assert client.put(url, json=body).status_code == 409  # stale version
    assert client.get(base).json()["state"] == "ready-for-checks"

    run = client.post(f"{base}/checks")
    assert run.status_code in (200, 201), run.text
    results = {r["ruleId"]: r for r in run.json()["results"]}
    assert results["PO_INVOICE_QUANTITY"]["outcome"] == "fail"
    assert results["INVOICE_DELIVERY_QUANTITY"]["outcome"] == "fail"
    unknowns = [u for e in client.get(f"{base}/exceptions").json()["items"] for u in e["unknowns"]]
    assert "invoice.line.A.quantity" in unknowns  # the printed line, not the renamed one
    # a blank on a retired line number is not listed back to the person
    keys = {v["fieldKey"] for v in client.get(f"{base}/values").json()["items"]}
    assert "invoice.line.A.quantity" in keys
