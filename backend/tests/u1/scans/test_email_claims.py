"""Buyer email claims: proposed by the reader, confirmed by a person, compared by code (packs 06, 08)."""

from __future__ import annotations

import pytest
import yaml
from sqlalchemy import text

from app.extraction.handler import build_handlers
from app.extraction.provider import RecordedExtractor
from app.rules import fields
from app.rules.full_checks import evaluate_all
from app.worker import Worker
from tests.u1.apihelp import new_case, signed_in
from tests.u1.e2e.test_full_packs import FILES, PACKS, _responses

CLAIMS = {
    "pk06-partial-delivery-en": ("paymentClaim", "partial", "We have paid half of invoice"),
    "pk08-conflicting-email-mixed": ("receivedQuantity", "80", "only 80 pieces arrived"),
}


def outcomes(values: dict[str, str | None]) -> set[tuple[str, str]]:
    return {(r.rule_id, r.outcome) for r in evaluate_all(values)}


ONE_LINE = {"invoice.line.L1.quantity": "100", "receipt.line.L1.receivedQuantity": "100"}


def test_claims_rules() -> None:
    conflict = ("INVOICE_RECEIPT_QUANTITY", "cannot-determine")
    assert conflict in outcomes({**ONE_LINE, "email.receivedQuantity": "80"})
    for claim in ("none", "100"):
        assert conflict not in outcomes({**ONE_LINE, "email.receivedQuantity": claim})
    two_lines = {**ONE_LINE, "invoice.line.L2.quantity": "5", "email.receivedQuantity": "80"}
    assert conflict not in outcomes(two_lines)  # the email names no line
    partial = ("REVIEW_PARTIAL_PAYMENT", "review")
    assert partial in outcomes({**ONE_LINE, "email.paymentClaim": "partial"})
    assert partial not in outcomes({**ONE_LINE, "email.paymentClaim": "full"})


def test_claims_need_a_person_and_can_be_dismissed() -> None:
    for key in ("email.receivedQuantity", "email.paymentClaim"):
        assert fields.is_money_affecting(key)
        assert fields.canonical_value(key, "none") == "none"
    with pytest.raises(fields.FieldError):
        fields.canonical_value("email.paymentClaim", "maybe")


@pytest.mark.db
@pytest.mark.parametrize("name", sorted(CLAIMS))
def test_pack_with_email_matches_ground_truth(name, settings, migrated_db, tmp_path) -> None:
    pack = PACKS / name
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    client.put("/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v1"})
    cid = new_case(client)["caseId"]
    for filename, kind in FILES.items():
        if (pack / filename).exists():
            client.post(
                f"/v1/cases/{cid}/documents",
                files=[("files", (filename, (pack / filename).read_bytes(), "application/pdf"))],
                data={"documentType": kind},
            )
    email = (pack / "buyer-email.txt").read_text()
    assert client.post(f"/v1/cases/{cid}/buyer-email", json={"text": email}).status_code == 201
    assert client.post(f"/v1/cases/{cid}/buyer-email", json={"text": email}).status_code == 422

    key, value, phrase = CLAIMS[name]
    quote = next(line for line in email.splitlines() if phrase in line)
    responses = _responses(pack)
    responses["buyer-email"] = {
        "values": [
            {"fieldKey": key, "rawValue": value, "page": 1, "quotedText": quote, "confidence": 0.9}
        ],
        "unresolved": [],
    }
    assert client.post(f"/v1/cases/{cid}/extractions").status_code == 202
    worker = Worker(db, build_handlers(settings, db, RecordedExtractor(responses)), "t")
    worker.tick()
    worker.drain()

    values = client.get(f"/v1/cases/{cid}/values").json()["items"]
    assert any(v["fieldKey"] == f"email.{key}" for v in values)
    # unconfirmed claims block the checks, like any other value that affects money
    assert client.post(f"/v1/cases/{cid}/checks").status_code == 409
    for v in values:
        if v["status"] == "unconfirmed":
            r = client.put(
                f"/v1/cases/{cid}/values/{v['fieldKey']}",
                json={"action": "confirm", "valueVersion": v["valueVersion"]},
            )
            assert r.status_code == 200, r.text
    assert client.post(f"/v1/cases/{cid}/checks").status_code in (200, 201)

    truth = yaml.safe_load((pack / "ground-truth.yaml").read_text())
    found = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    expected = {(e["ruleId"], e["outcome"]) for e in truth["expectedExceptions"]}
    assert expected <= {(e["ruleId"], e["outcome"]) for e in found}
    for item in expected:
        match = next(e for e in found if (e["ruleId"], e["outcome"]) == item)
        assert match["statements"] and match["statements"][0]["sources"]
