"""Step 24: the walking skeleton end to end, through the real API, worker, database and file mailbox.

Sign up and verify from the mailbox, upload the two synthetic PDFs, extract with the recorded
provider, confirm both quantities, run the check (120 against 100, difference 20), read the one cited
exception, draft, request approval, approve once, find exactly one message in the mailbox and the
case in ``sent``, repeat the approve with the same key (no second message), and look at the audit log.
"""

from __future__ import annotations

import io
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.delivery.mail import FileMailbox, read_mailbox
from app.extraction.handler import build_handlers
from app.extraction.provider import RecordedExtractor
from app.main import create_app
from app.platform.db import Database
from app.platform.logging import configure_logging
from app.platform.models import AuditEntry
from app.settings import Settings
from app.worker import Worker
from tests.u1.apihelp import ORIGIN, REPO_ROOT, recorded_responses
from tests.u1.contract.shapes import assert_shape

pytestmark = pytest.mark.db

FIXTURES = REPO_ROOT / "data" / "fixtures" / "u1"
EMAIL, PASSWORD = "owner@acme.example.test", "correct horse battery"
DOCUMENT_TEXT = (
    "Widget A4",
    "PURCHASE ORDER",
    "Quantity: 100 units",
    "Quantity: 120 units",
    "Globex Retail",
)


def p95(samples: list[float]) -> float:
    ordered = sorted(samples)
    return ordered[max(0, int(len(ordered) * 0.95 + 0.999999) - 1)]


def approved_messages(mailbox: FileMailbox) -> list[dict]:
    return [m for m in read_mailbox(mailbox.root) if m["kind"] == "approved"]


def test_walking_skeleton(settings: Settings, migrated_db: Database, tmp_path: Path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    log = io.StringIO()
    configure_logging(log)
    mailbox = FileMailbox(settings.mailbox_root)
    statuses: list[int] = []
    client = TestClient(
        create_app(settings, db=migrated_db, mail=mailbox), raise_server_exceptions=False
    )
    client.event_hooks["response"] = [lambda response: statuses.append(response.status_code)]

    # W1: sign up, verify from the mailbox, sign in
    assert (
        client.post(
            "/v1/auth/signup",
            json={"email": EMAIL, "password": PASSWORD, "workspaceName": "Acme Supplies"},
            headers=ORIGIN,
        ).status_code
        == 202
    )
    token = re.search(r"token=([\w-]+)", read_mailbox(mailbox.root)[0]["body"]).group(1)  # type: ignore[union-attr]
    assert (
        client.post("/v1/auth/verify-email", json={"token": token}, headers=ORIGIN).status_code
        == 204
    )
    me = client.post(
        "/v1/auth/login", json={"email": EMAIL, "password": PASSWORD}, headers=ORIGIN
    ).json()
    assert_shape(me, "Me")
    client.headers["X-CSRF-Token"] = me["csrfToken"]
    assert me["role"] == "owner" and me["aiProcessingEnabled"] is False

    # W2: Owner turns AI processing on with the consent notice
    setting = client.put(
        "/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "2026-12"}
    ).json()
    assert_shape(setting, "AiProcessingSetting")
    assert setting["enabled"] is True and setting["consentedBy"] == me["userId"]

    # W3: buyer, saved contact, case
    buyer = client.post("/v1/buyers", json={"name": "Globex Retail Ltd"}).json()
    assert_shape(buyer, "Buyer")
    contact = client.post(
        f"/v1/buyers/{buyer['buyerId']}/contacts",
        json={"name": "Ana Rao", "email": "ana@globex.example.test"},
    ).json()
    assert_shape(contact, "Contact")
    case = client.post(
        "/v1/cases",
        json={"buyerId": buyer["buyerId"], "poReference": "PO-100", "invoiceNumber": "INV-900"},
    ).json()
    assert_shape(case, "Case")
    cid = case["caseId"]
    assert case["state"] == "new" and case["caseNumber"] == "C-0001"

    # W4: upload the two synthetic PDFs
    for name, kind in (("po.pdf", "po"), ("invoice.pdf", "invoice")):
        r = client.post(
            f"/v1/cases/{cid}/documents",
            files=[("files", (name, (FIXTURES / name).read_bytes(), "application/pdf"))],
            data={"documentType": kind},
        )
        assert r.status_code == 207 and r.json()["refused"] == []
        assert_shape(r.json(), "UploadResult")
    docs = client.get(f"/v1/cases/{cid}/documents").json()["items"]
    assert len(docs) == 2
    for doc in docs:
        assert_shape(doc, "Document")
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "documents-ready"

    # W5: extraction in the background, polled until it succeeds
    job = client.post(f"/v1/cases/{cid}/extractions")
    assert job.status_code == 202
    assert_shape(job.json(), "Job")
    worker = Worker(
        migrated_db,
        build_handlers(settings, migrated_db, RecordedExtractor(recorded_responses())),
        "e2e-worker",
    )
    worker.tick()
    worker.drain()
    polled = client.get(f"/v1/jobs/{job.json()['jobId']}").json()
    assert polled["status"] == "succeeded" and polled["failureReason"] is None
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "values-review"
    assert "worker_heartbeat" in log.getvalue()

    # W6: review values; every money-affecting value starts unconfirmed with its source
    listed = client.get(f"/v1/cases/{cid}/values").json()
    assert_shape(listed, "ValueList")
    by_key = {v["fieldKey"]: v for v in listed["items"]}
    assert by_key["invoice.line.L1.quantity"]["source"]["quotedText"] == "Quantity: 120 units"
    assert by_key["po.line.L1.quantity"]["status"] == "unconfirmed"
    for key in ("po.line.L1.quantity", "invoice.line.L1.quantity"):
        saved = client.put(
            f"/v1/cases/{cid}/values/{key}", json={"action": "confirm", "valueVersion": 1}
        )
        assert saved.status_code == 200
        assert_shape(saved.json(), "Value")
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "ready-for-checks"
    assert approved_messages(mailbox) == []  # nothing is sent before an approval

    # W7: the check fails with a difference of 20 and one exception cites both documents
    run = client.post(f"/v1/cases/{cid}/checks")
    assert run.status_code == 200
    assert_shape(run.json(), "CheckRun")
    (result,) = [r for r in run.json()["results"] if r["ruleId"] == "PO_INVOICE_QUANTITY"]
    assert (result["outcome"], result["comparedValues"]["difference"]) == ("fail", "20")
    (exception,) = client.get(f"/v1/cases/{cid}/exceptions").json()["items"]
    assert_shape(exception, "CaseException")
    (statement,) = exception["statements"]
    assert {s["quotedText"] for s in statement["sources"]} == {
        "Quantity: 100 units",
        "Quantity: 120 units",
    }

    # W8 to W9: draft, request approval, Owner previews the exact message
    draft = client.post(
        f"/v1/cases/{cid}/drafts",
        json={
            "exceptionIds": [exception["exceptionId"]],
            "proposedContactId": contact["contactId"],
        },
    )
    assert draft.status_code == 201
    assert_shape(draft.json(), "Draft")
    approval = client.post(f"/v1/drafts/{draft.json()['draftId']}/approval-requests").json()
    assert_shape(approval, "Approval")
    assert client.get(f"/v1/cases/{cid}").json()["state"] == "awaiting-approval"
    preview = client.get(f"/v1/approvals/{approval['approvalId']}").json()
    assert_shape(preview, "ApprovalPreview")
    assert preview["selectedContactId"] == contact["contactId"]
    assert any(
        w["code"] == "contact_new_or_changed" and w["requiresAddressCheck"]
        for w in preview["warnings"]
    )
    assert approved_messages(mailbox) == []

    # W10: approve once; exactly one message; the case is sent
    body = {
        "selectedContactId": contact["contactId"],
        "contentHash": preview["contentHash"],
        "caseContentVersion": preview["caseContentVersion"],
        "addressChecked": True,
    }
    first = client.post(
        f"/v1/approvals/{approval['approvalId']}/approve",
        json=body,
        headers={"Idempotency-Key": "e2e-key-1"},
    )
    assert first.status_code == 202 and first.json()["sendResult"] == "sent"
    assert_shape(first.json(), "Approval")
    (message,) = approved_messages(mailbox)
    assert (
        message["to"] == "ana@globex.example.test"
        and "120" in message["body"]
        and "100" in message["body"]
    )
    sent_case = client.get(f"/v1/cases/{cid}").json()
    assert sent_case["state"] == "sent" and sent_case["sendMarker"] == "none"
    kinds = [e["kind"] for e in client.get(f"/v1/cases/{cid}/timeline").json()["items"]]
    assert {"case-created", "document-added", "checks-run", "approved", "sent"} <= set(kinds)

    # W11: the same request again returns the first result and sends nothing more
    again = client.post(
        f"/v1/approvals/{approval['approvalId']}/approve",
        json=body,
        headers={"Idempotency-Key": "e2e-key-1"},
    )
    assert again.status_code == 202 and again.json() == first.json()
    assert len(approved_messages(mailbox)) == 1

    # Audit: the actions used are there, and no entry holds document or message text
    with migrated_db.begin() as s:
        entries = list(s.execute(select(AuditEntry)).scalars())
        actions = {e.action for e in entries}
        dump = " ".join(str(vars(e)) for e in entries)
    used = {
        "sign-up", "email-verified", "sign-in", "ai-processing-changed", "buyer-created",
        "contact-added", "case-created", "document-uploaded", "extraction-run", "value-confirmed",
        "check-run", "draft-created", "approval-requested", "approval-approved",
        "send-attempted", "send-result",
    }  # fmt: skip
    assert used <= actions
    for secret in (*DOCUMENT_TEXT, message["subject"], "ana@globex.example.test"):
        assert secret not in dump, secret
    for secret in (*DOCUMENT_TEXT, PASSWORD):
        assert secret not in log.getvalue(), secret

    # No server error anywhere in the flow
    assert statuses and max(statuses) < 500

    # NFR5.1/5.2: the case page, 20 runs, 95th percentile under 500 ms
    durations: list[float] = []
    for _ in range(20):
        started = time.perf_counter()
        assert client.get(f"/v1/cases/{cid}").status_code == 200
        durations.append(time.perf_counter() - started)
    assert p95(durations) < 0.5, f"p95 {p95(durations):.3f}s"
