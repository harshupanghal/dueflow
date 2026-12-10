"""Synthetic U14 packs through upload, extraction, confirmation and the full checks.

The extractor replays answers built from each pack's ground truth, with the quote taken from the
real PDF text. This tests the pipeline and the rules, never the accuracy of a model.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import pytest
import yaml
from pypdf import PdfReader
from sqlalchemy import text

from app.extraction.handler import build_handlers
from app.extraction.provider import RecordedExtractor
from app.extraction.validate import ROLE_OF
from app.rules import fields
from app.worker import Worker
from tests.u1.apihelp import REPO_ROOT, new_case, signed_in

PACKS = REPO_ROOT / "data" / "fixtures" / "packs"
FILES = {
    "po.pdf": "po",
    "invoice.pdf": "invoice",
    "delivery-challan.pdf": "delivery-evidence",
    "grn.pdf": "buyer-receipt",
}


def _responses(pack: Path) -> dict[str, Any]:
    truth = yaml.safe_load((pack / "ground-truth.yaml").read_text())
    out: dict[str, Any] = {}
    for name, kind in FILES.items():
        if not (pack / name).exists():
            continue
        page = PdfReader(io.BytesIO((pack / name).read_bytes())).pages[0].extract_text()
        role, values = ROLE_OF[kind], []
        for item in truth["values"]:
            key, expected = item["fieldKey"], str(item["expected"])
            if item["documentId"] != name or not fields.is_known(key) or not key.startswith(role):
                continue
            parsed = fields.parse_key(key)
            assert parsed is not None
            start = f"{parsed[1]} |" if parsed[1] else ""
            quote = next(
                line for line in page.splitlines() if line.startswith(start) and expected in line
            )
            values.append(
                {
                    "fieldKey": key.split(".", 1)[1],
                    "rawValue": expected,
                    "page": 1,
                    "quotedText": quote,
                    "confidence": 0.99,
                }
            )
        out[kind] = {"values": values, "unresolved": []}
    return out


@pytest.mark.parametrize(
    "name",
    [
        "pk01-clean-match-en",
        "pk02-quantity-mismatch-en",
        "pk03-price-mismatch-en",
        "pk04-missing-document-en",
        "pk09-clean-match-hi",
        "pk05-po-reference-or-expiry-en",
        "pk10-quantity-mismatch-mixed",
    ],
)
def test_pack_exceptions_match_ground_truth(name, settings, migrated_db, tmp_path) -> None:
    pack = PACKS / name
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    client.put("/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v1"})
    cid = new_case(client)["caseId"]
    for filename, kind in FILES.items():
        if (pack / filename).exists():
            r = client.post(
                f"/v1/cases/{cid}/documents",
                files=[("files", (filename, (pack / filename).read_bytes(), "application/pdf"))],
                data={"documentType": kind},
            )
            assert r.json()["accepted"], r.text
    assert client.post(f"/v1/cases/{cid}/extractions").status_code == 202
    worker = Worker(db, build_handlers(settings, db, RecordedExtractor(_responses(pack))), "t")
    worker.tick()
    worker.drain()

    values = client.get(f"/v1/cases/{cid}/values").json()["items"]
    assert [v["fieldKey"] for v in values if v["status"] == "unresolved"] == []
    for value in values:
        if value["moneyAffecting"]:
            body = {"action": "confirm", "valueVersion": value["valueVersion"]}
            r = client.put(f"/v1/cases/{cid}/values/{value['fieldKey']}", json=body)
            assert r.status_code == 200, r.text

    run = client.post(f"/v1/cases/{cid}/checks")
    assert run.status_code == 200, run.text
    truth = yaml.safe_load((pack / "ground-truth.yaml").read_text())
    expected = {(e["ruleId"], e.get("lineRef"), e["outcome"]) for e in truth["expectedExceptions"]}
    found = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    assert {(e["ruleId"], e.get("lineRef"), e["outcome"]) for e in found} == expected
    assert all(e["statements"] for e in found if e["outcome"] == "fail")
    if found:
        ids = [e["exceptionId"] for e in found]
        draft = client.post(f"/v1/cases/{cid}/drafts", json={"exceptionIds": ids})
        if any(e["statements"] for e in found):
            assert draft.status_code == 201, draft.text
            assert draft.json()["citations"]
        else:  # nothing citable: no message can be drafted
            assert draft.json()["error"]["details"]["reason"] == "no_cited_statement"
