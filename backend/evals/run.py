"""Runs one fixture pack through the real app and collects raw results (FR14.3).

Only read and review-style endpoints are called: create a case, upload documents, extract, confirm
values, match lines, run checks, read exceptions. No draft, approval or send ever runs here, so an
evaluation run makes 0 automatic outbound messages (NFR4) by construction.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.platform.db import Database
from app.platform.job_types import Handler
from app.platform.models import ExtractionRun
from app.worker import Worker
from evals.packs import Pack, mime_of, upload_type


@dataclass(frozen=True)
class ValueResult:
    field_key: str
    status: str
    proposed_value: str | None


@dataclass(frozen=True)
class ExceptionResult:
    rule_id: str
    outcome: str
    line_ref: str | None
    has_statement: bool


@dataclass(frozen=True)
class Usage:
    calls: int
    tokens: int
    estimated_cost: str


@dataclass(frozen=True)
class PackRun:
    pack_id: str
    case_id: str
    extraction_failed: str | None  # the job's failureReason, or None when it succeeded
    values: tuple[ValueResult, ...]
    exceptions: tuple[ExceptionResult, ...]
    usage: Usage
    elapsed_seconds: float


def _upload(client: TestClient, case_id: str, pack: Pack) -> None:
    for doc in pack.documents:
        data = (pack.folder / doc.document_id).read_bytes()
        if doc.document_type == "buyer-email":
            client.post(f"/v1/cases/{case_id}/buyer-email", json={"text": data.decode("utf-8")})
        else:
            client.post(
                f"/v1/cases/{case_id}/documents",
                files=[("files", (doc.document_id, data, mime_of(doc.format)))],
                data={"documentType": upload_type(doc.document_type)},
            )


def _confirm_all(client: TestClient, case_id: str) -> None:
    """Confirm every proposed value as extracted, including a wrong one: the harness measures what the
    pipeline does with what the AI actually read, not a human-corrected version of it."""
    for v in client.get(f"/v1/cases/{case_id}/values").json()["items"]:
        if v["status"] == "unconfirmed":
            client.put(
                f"/v1/cases/{case_id}/values/{v['fieldKey']}",
                json={"action": "confirm", "valueVersion": v["valueVersion"]},
            )


def _match_lines(client: TestClient, case_id: str) -> None:
    """Match every PO line to the invoice (and delivery) line of the same reference.

    All ten golden packs use the same line reference across documents (``data/fixtures/packs``), so
    this is the correct pairing for them; it is not a general matching strategy.
    """
    matches = client.get(f"/v1/cases/{case_id}/line-matches").json()
    invoice_refs = {ln["lineRef"] for ln in matches["invoiceLines"]}
    delivery_refs = {ln["lineRef"] for ln in matches["deliveryLines"]}
    for ln in matches["poLines"]:
        ref = ln["lineRef"]
        body: dict[str, Any] = {"poLineRef": ref, "matchVersion": 0}
        if ref in invoice_refs:
            body["status"] = "confirmed"
            body["invoiceLineRef"] = ref
            if ref in delivery_refs:
                body["deliveryLineRef"] = ref
        else:
            body["status"] = "no-match"
        client.put(f"/v1/cases/{case_id}/line-matches", json=body)


def _usage(db: Database, case_id: str) -> Usage:
    with db.begin() as session:
        runs = list(
            session.execute(select(ExtractionRun).where(ExtractionRun.case_id == case_id)).scalars()
        )
    calls = sum(r.calls for r in runs)
    tokens = sum(r.tokens for r in runs)
    cost = sum((r.estimated_cost for r in runs), start=Decimal("0"))
    return Usage(calls, tokens, str(cost))


def run_pack(client: TestClient, db: Database, handlers: dict[str, Handler], pack: Pack) -> PackRun:
    """Create one case for ``pack``, drive it to ``checks-complete`` (or a failed extraction), score later."""
    start = time.monotonic()
    buyer = client.post("/v1/buyers", json={"name": pack.pack_id}).json()
    case = client.post(
        "/v1/cases", json={"buyerId": buyer["buyerId"], "poReference": pack.pack_id}
    ).json()
    case_id = case["caseId"]
    _upload(client, case_id, pack)
    started = client.post(f"/v1/cases/{case_id}/extractions")
    extraction_failed: str | None = None
    if started.status_code == 202:
        worker = Worker(db, handlers, f"eval-{pack.pack_id}")
        worker.tick()
        worker.drain()
        job = client.get(f"/v1/jobs/{started.json()['jobId']}").json()
        if job["status"] == "failed":
            extraction_failed = job["failureReason"]
    else:
        extraction_failed = started.json().get("error", {}).get("code", "extraction_not_started")

    values: tuple[ValueResult, ...] = ()
    exceptions: tuple[ExceptionResult, ...] = ()
    if extraction_failed is None:
        _confirm_all(client, case_id)
        _match_lines(client, case_id)
        values = tuple(
            ValueResult(v["fieldKey"], v["status"], v["currentValue"])
            for v in client.get(f"/v1/cases/{case_id}/values").json()["items"]
        )
        checks = client.post(f"/v1/cases/{case_id}/checks")
        if checks.status_code == 200:
            exceptions = tuple(
                ExceptionResult(e["ruleId"], e["outcome"], e.get("lineRef"), bool(e["statements"]))
                for e in client.get(f"/v1/cases/{case_id}/exceptions").json()["items"]
            )
        else:
            extraction_failed = checks.json().get("error", {}).get("code", "checks_blocked")

    return PackRun(
        pack_id=pack.pack_id,
        case_id=case_id,
        extraction_failed=extraction_failed,
        values=values,
        exceptions=exceptions,
        usage=_usage(db, case_id),
        elapsed_seconds=time.monotonic() - start,
    )
