"""FR5.2: with AI processing off, a person can type the values and run the checks."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tests.u1.apihelp import PO_LINES, build_pdf, new_case, signed_in

pytestmark = pytest.mark.db


def test_typed_values_reach_the_checks_but_not_a_message(settings, migrated_db, tmp_path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    case_id = new_case(client)["caseId"]
    upload = client.post(
        f"/v1/cases/{case_id}/documents",
        files=[("files", ("po.pdf", build_pdf(PO_LINES), "application/pdf"))],
        data={"documentType": "po"},
    )
    assert upload.json()["accepted"]
    assert "edit-values" in client.get(f"/v1/cases/{case_id}").json()["allowedActions"]

    for key, value in (("po.line.L1.quantity", "100"), ("invoice.line.L1.quantity", "120")):
        r = client.put(
            f"/v1/cases/{case_id}/values/{key}",
            json={"action": "enter", "value": value, "valueVersion": 0},
        )
        assert r.status_code == 200, r.text
    assert client.post(f"/v1/cases/{case_id}/checks").status_code in (200, 201)
    found = client.get(f"/v1/cases/{case_id}/exceptions").json()["items"]
    assert found and found[0]["statements"] == []  # no document source, so nothing is quoted
    draft = client.post(
        f"/v1/cases/{case_id}/drafts", json={"exceptionIds": [found[0]["exceptionId"]]}
    )
    assert draft.status_code == 409
