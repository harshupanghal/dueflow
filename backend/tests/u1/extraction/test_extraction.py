"""Step 15: AI adapter, gate, extraction job, values stored with source, logs without text."""

from __future__ import annotations

import io
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx
import pytest
from sqlalchemy import select, text

from app.extraction import provider
from app.extraction.handler import build_extractor, build_handlers
from app.extraction.provider import AiError, AiGateProof, AnthropicExtractor, RecordedExtractor
from app.platform import jobs
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.logging import configure_logging
from app.platform.models import AppUser, ConfirmedValue, ExtractedValue, ExtractionRun, Job
from app.settings import Settings
from app.worker import Worker
from tests.u1.apihelp import INVOICE_LINES, PO_LINES, REPO_ROOT, build_pdf, new_case, signed_in

pytestmark = pytest.mark.db

PO, INVOICE = build_pdf(PO_LINES), build_pdf(INVOICE_LINES)
RECORDED = json.loads((REPO_ROOT / "data/fixtures/u1/recorded-extraction.json").read_text())


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db, settings


def enable_ai(client) -> None:
    r = client.put(
        "/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v1"}
    )
    assert r.status_code == 200


def case_with_docs(client, *, po=PO, invoice=INVOICE):
    case = new_case(client)
    for name, data, kind in (("po.pdf", po, "po"), ("invoice.pdf", invoice, "invoice")):
        r = client.post(
            f"/v1/cases/{case['caseId']}/documents",
            files=[("files", (name, data, "application/pdf"))],
            data={"documentType": kind},
        )
        assert r.json()["accepted"], r.text
    return case


def run_worker(db, settings, extractor) -> None:
    worker = Worker(db, build_handlers(settings, db, extractor), "test-worker")
    worker.tick()
    worker.drain()


def start(client, case_id):
    return client.post(f"/v1/cases/{case_id}/extractions")


# --- starting ---------------------------------------------------------------------------------


def test_flag_off_refuses_and_makes_no_provider_call(env) -> None:
    client, _, db, settings = env
    case = case_with_docs(client)
    r = start(client, case["caseId"])
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "ai_processing_off"
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    assert extractor.calls == 0
    with db.begin() as s:
        assert s.execute(select(Job)).scalars().all() == []


def test_no_documents_and_unknown_case(env) -> None:
    client, *_ = env
    enable_ai(client)
    case = new_case(client)
    r = start(client, case["caseId"])
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "documents_missing"
    assert start(client, "nope").status_code == 404


def test_one_active_job_per_case(env) -> None:
    client, *_ = env
    enable_ai(client)
    case = case_with_docs(client)
    first = start(client, case["caseId"])
    assert first.status_code == 202 and first.json()["status"] == "queued"
    second = start(client, case["caseId"])
    assert second.status_code == 202 and second.json()["jobId"] == first.json()["jobId"]


# --- running with the recorded response ---------------------------------------------------------


def test_recorded_response_end_to_end(env) -> None:
    client, ws_id, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    assert client.get(f"/v1/jobs/{job_id}").json()["status"] == "succeeded" and extractor.calls == 2
    detail = client.get(f"/v1/cases/{case['caseId']}").json()
    assert detail["state"] == "values-review"
    with db.begin() as s:
        values = {v.field_key: v for v in s.execute(select(ConfirmedValue)).scalars()}
        assert set(values) == {
            "po.poReference",
            "po.line.L1.quantity",
            "invoice.poReference",
            "invoice.line.L1.quantity",
        }
        qty = values["po.line.L1.quantity"]
        assert (qty.current_value, qty.status, qty.money_affecting) == ("100", "unconfirmed", True)
        assert values["po.poReference"].money_affecting is False
        sources = {e.field_key: e for e in s.execute(select(ExtractedValue)).scalars()}
        assert (
            sources["invoice.line.L1.quantity"].page == 1
            and sources["invoice.line.L1.quantity"].quoted_text == "Quantity: 120 units"
        )
        assert sources["po.line.L1.quantity"].confidence == Decimal("0.960")
        runs = s.execute(select(ExtractionRun)).scalars().all()
        assert len(runs) == 2 and all(r.status == "succeeded" and r.calls == 1 for r in runs)


def test_flag_turned_off_before_the_call_stops_the_job(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    client.put("/v1/workspace/ai-processing", json={"enabled": False})
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    job = client.get(f"/v1/jobs/{job_id}").json()
    assert (job["status"], job["failureReason"]) == (
        "failed",
        "ai_processing_off",
    ) and extractor.calls == 0


def test_unresolved_value_has_no_guess(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    responses = json.loads(json.dumps(RECORDED))
    responses["po"]["values"] = [responses["po"]["values"][0]]
    responses["po"]["unresolved"] = ["line.L1.quantity"]
    run_worker(db, settings, RecordedExtractor(responses))
    with db.begin() as s:
        cv = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "po.line.L1.quantity")
        ).scalar_one()
        assert (cv.status, cv.current_value, cv.original_value) == ("unresolved", None, None)
        ev = s.execute(
            select(ExtractedValue).where(ExtractedValue.field_key == "po.line.L1.quantity")
        ).scalar_one()
        assert (ev.status, ev.raw_value, ev.page, ev.quoted_text) == (
            "unresolved",
            None,
            None,
            None,
        )


def test_quote_not_on_the_page_or_bad_number_is_stored_unresolved(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    responses = json.loads(json.dumps(RECORDED))
    responses["po"]["values"][1]["quotedText"] = "Quantity: 999 units"  # not in the document
    responses["invoice"]["values"][1]["rawValue"] = "about a hundred"
    run_worker(db, settings, RecordedExtractor(responses))
    with db.begin() as s:
        status = {v.field_key: v.status for v in s.execute(select(ConfirmedValue)).scalars()}
    assert (
        status["po.line.L1.quantity"] == "unresolved"
        and status["invoice.line.L1.quantity"] == "unresolved"
    )
    assert status["po.poReference"] == "unconfirmed"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda r: r["po"]["values"][0].update(fieldKey="grandTotal"),
        lambda r: r["po"]["values"][0].update(page=9),
        lambda r: r["po"]["values"][0].update(confidence=1.5),
        lambda r: r["po"]["values"][0].update(quotedText=""),
        lambda r: r["po"]["values"].append(dict(r["po"]["values"][0])),
        lambda r: r["po"].update(unresolved=["bogus"]),
        lambda r: r["po"].update(values="nope"),
        lambda r: r["po"]["values"].append("string"),
        lambda r: r["po"]["values"][0].update(rawValue=100),
        lambda r: r["po"]["values"][0].update(page="1"),
        lambda r: r["po"]["values"][0].update(confidence="high"),
        lambda r: r["po"].update(unresolved="x"),
    ],
)
def test_invalid_output_stores_nothing_and_fails_the_job(env, mutate) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    responses = json.loads(json.dumps(RECORDED))
    mutate(responses)
    run_worker(db, settings, RecordedExtractor(responses))
    assert client.get(f"/v1/jobs/{job_id}").json()["failureReason"] == "invalid_output"
    with db.begin() as s:
        assert (
            s.execute(select(ConfirmedValue)).scalars().all() == []
            and s.execute(select(ExtractedValue)).scalars().all() == []
        )
    assert client.get(f"/v1/cases/{case['caseId']}").json()["state"] == "documents-ready"


def test_invalid_output_in_the_second_document_stores_nothing_from_the_first(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    responses = json.loads(json.dumps(RECORDED))
    responses["po"]["values"][0]["fieldKey"] = "bad"  # documents are read invoice then po
    run_worker(db, settings, RecordedExtractor(responses))
    with db.begin() as s:
        assert s.execute(select(ExtractedValue)).scalars().all() == []


@pytest.mark.parametrize(
    ("kind", "reason"),
    [
        ("timeout", "provider_timeout"),
        ("unavailable", "provider_unavailable"),
        ("refused", "provider_refused"),
    ],
)
def test_provider_errors_fail_the_job_with_a_reason(env, kind, reason) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]

    class Failing:
        def extract_fields(self, proof, document_type, pages):
            raise AiError(kind)

    run_worker(db, settings, Failing())
    assert client.get(f"/v1/jobs/{job_id}").json()["failureReason"] == reason


def test_no_extractor_configured_fails_cleanly(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    run_worker(db, settings, None)
    assert client.get(f"/v1/jobs/{job_id}").json()["failureReason"] == "provider_unavailable"
    assert build_extractor(settings) is None


def test_missing_file_and_unreadable_pdf_fail_the_job(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    for f in settings.document_root.glob("*/*.bin"):
        f.unlink()
    run_worker(db, settings, RecordedExtractor(RECORDED))
    assert client.get(f"/v1/jobs/{job_id}").json()["failureReason"] == "document_unreadable"


def test_pdf_that_passed_upload_but_cannot_be_read_later(env, monkeypatch) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    from app.extraction import page_text

    monkeypatch.setattr(
        page_text, "PdfReader", lambda *_a, **_k: (_ for _ in ()).throw(ValueError("TEXT"))
    )
    run_worker(db, settings, RecordedExtractor(RECORDED))
    assert client.get(f"/v1/jobs/{job_id}").json()["failureReason"] == "document_unreadable"


def test_rerun_never_overwrites_a_confirmed_value(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    run_worker(db, settings, RecordedExtractor(RECORDED))
    with db.begin() as s:
        cv = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "po.line.L1.quantity")
        ).scalar_one()
        user_id = s.execute(select(AppUser.user_id)).scalars().first()
        cv.status, cv.current_value, cv.confirmed_by, cv.confirmed_at = (
            "corrected",
            "110",
            user_id,
            utc_now(),
        )
        other = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "invoice.line.L1.quantity")
        ).scalar_one()
        other.status, other.current_value = "unresolved", None
    set_state(db, case["caseId"], "documents-ready")  # BR3.2 only starts from documents-ready
    start(client, case["caseId"])
    run_worker(db, settings, RecordedExtractor(RECORDED))
    with db.begin() as s:
        cvs = {v.field_key: v for v in s.execute(select(ConfirmedValue)).scalars()}
        assert (cvs["po.line.L1.quantity"].status, cvs["po.line.L1.quantity"].current_value) == (
            "corrected",
            "110",
        )
        assert (
            cvs["invoice.line.L1.quantity"].status,
            cvs["invoice.line.L1.quantity"].current_value,
        ) == ("unconfirmed", "120")
        assert cvs["invoice.line.L1.quantity"].version == 2


def test_logs_hold_no_document_text(env) -> None:
    client, _, db, settings = env
    buffer = io.StringIO()
    configure_logging(buffer)
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    run_worker(db, settings, RecordedExtractor(RECORDED))
    logs = buffer.getvalue()
    assert "extraction_finished" in logs
    for secret in ("Widget A4", "PURCHASE ORDER", "Quantity: 100", "Globex"):
        assert secret not in logs


# --- gate proof and adapter ---------------------------------------------------------------------


def test_gate_proof_is_single_use_and_expires() -> None:
    now = utc_now()
    proof = AiGateProof("w", now)
    proof.consume(lambda: now)
    with pytest.raises(AiError) as err:
        proof.consume(lambda: now)
    assert err.value.kind == "ai_processing_off"
    old = AiGateProof("w", now - timedelta(seconds=11))
    with pytest.raises(AiError):
        old.consume(lambda: now)


def test_recorded_extractor_refuses_without_proof_or_response() -> None:
    extractor = RecordedExtractor(RECORDED)
    used = AiGateProof("w", utc_now(), used=True)
    with pytest.raises(AiError):
        extractor.extract_fields(used, "po", [])
    with pytest.raises(AiError) as err:
        extractor.extract_fields(AiGateProof("w", utc_now()), "delivery-evidence", [])
    assert err.value.kind == "refused"


class FakeMessages:
    def __init__(self, script: list[Any]) -> None:
        self.script, self.calls = script, []

    def create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=step)],
            usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
        )


def make_anthropic(script: list[Any]):
    sleeps: list[float] = []
    client = SimpleNamespace(messages=FakeMessages(script))
    extractor = AnthropicExtractor(
        "key", "model-x", client=client, sleep=sleeps.append, jitter=lambda: 0.0
    )
    return extractor, client.messages, sleeps


def status_error(code: int) -> anthropic.APIStatusError:
    request = httpx.Request("POST", "https://api.example.test")
    return anthropic.APIStatusError(
        "boom TEXT", response=httpx.Response(code, request=request), body=None
    )


GOOD = json.dumps(RECORDED["po"])


def test_anthropic_success_single_call_no_tools_and_usage() -> None:
    extractor, messages, sleeps = make_anthropic([GOOD])
    out = extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["page one text"])
    assert len(out.values) == 2 and out.usage.calls == 1 and out.usage.tokens == 1200
    assert out.usage.estimated_cost == Decimal("0.0060")
    (call,) = messages.calls
    assert (
        "tools" not in call
        and call["timeout"] == 60.0
        and "page one text" in call["messages"][0]["content"]
    )
    assert sleeps == []


def test_anthropic_retries_transient_errors_twice_with_backoff_then_gives_up() -> None:
    timeout = anthropic.APITimeoutError(request=httpx.Request("POST", "https://x.example.test"))
    extractor, messages, sleeps = make_anthropic([timeout, status_error(503), GOOD])
    assert extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["t"]).values
    assert sleeps == [1.0, 2.0] and len(messages.calls) == 3
    extractor, messages, sleeps = make_anthropic([timeout, timeout, timeout])
    with pytest.raises(AiError) as err:
        extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["t"])
    assert err.value.kind == "timeout" and len(messages.calls) == 3 and "TEXT" not in str(err.value)


@pytest.mark.parametrize(
    ("error", "kind", "calls"),
    [
        (status_error(400), "refused", 1),
        (status_error(401), "refused", 1),
        (status_error(429), "unavailable", 3),
        (status_error(500), "unavailable", 3),
        (
            anthropic.APIConnectionError(request=httpx.Request("POST", "https://x.example.test")),
            "unavailable",
            3,
        ),
        (RuntimeError("other"), "unavailable", 3),
    ],
)
def test_anthropic_error_classification(error, kind, calls) -> None:
    extractor, messages, _ = make_anthropic([error] * 3)
    with pytest.raises(AiError) as err:
        extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["t"])
    assert err.value.kind == kind and len(messages.calls) == calls


def test_anthropic_non_json_is_invalid_output_and_proof_is_required() -> None:
    extractor, _, _ = make_anthropic(["this is not json"])
    with pytest.raises(AiError) as err:
        extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["t"])
    assert err.value.kind == "invalid_output"
    extractor, messages, _ = make_anthropic([GOOD])
    with pytest.raises(AiError):
        extractor.extract_fields(AiGateProof("w", utc_now(), used=True), "po", ["t"])
    assert messages.calls == []


def test_build_extractor_uses_the_key_when_present(settings: Settings, monkeypatch) -> None:
    from pydantic import SecretStr

    keyed = settings.model_copy(update={"ai_api_key": SecretStr("k")})
    monkeypatch.setattr(
        provider.AnthropicExtractor,
        "__init__",
        lambda self, key, model, **kw: setattr(self, "model", model),
    )
    assert build_extractor(keyed).model == keyed.ai_model  # type: ignore[union-attr]


def test_job_row_helpers_still_agree(env) -> None:
    _, _, db, _ = env
    assert jobs.running_count(db) == 0


# --- R-01: start guards (BR3.2) -----------------------------------------------------------------


def set_state(db, case_id: str, state: str) -> None:
    with db.begin() as s:
        s.execute(
            text('update "case" set state = :st where case_id = :c'), {"st": state, "c": case_id}
        )


@pytest.mark.parametrize("state", ["values-review", "checks-complete", "awaiting-approval", "sent"])
def test_r01_case_past_documents_ready_is_refused_with_no_job_and_no_provider_call(
    env, state
) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    set_state(db, case["caseId"], state)
    r = start(client, case["caseId"])
    assert r.status_code == 409 and r.json()["error"]["details"]["reason"] == "case_state"
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    assert extractor.calls == 0
    with db.begin() as s:
        assert s.execute(select(Job)).scalars().all() == []
    assert client.get(f"/v1/cases/{case['caseId']}").json()["state"] == state


@pytest.mark.parametrize("missing", ["po", "invoice"])
def test_r01_missing_po_or_invoice_is_refused_as_documents_missing(env, missing) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = new_case(client)
    present = "invoice" if missing == "po" else "po"
    data = INVOICE if present == "invoice" else PO
    r = client.post(
        f"/v1/cases/{case['caseId']}/documents",
        files=[("files", (f"{present}.pdf", data, "application/pdf"))],
        data={"documentType": present},
    )
    assert r.json()["accepted"], r.text
    refused = start(client, case["caseId"])
    body = refused.json()["error"]["details"]
    assert refused.status_code == 409 and body["reason"] == "documents_missing"
    assert body["missing"] == [missing]
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    assert extractor.calls == 0
    with db.begin() as s:
        assert s.execute(select(Job)).scalars().all() == []


def test_r01_second_start_returns_the_first_job(env) -> None:
    client, _, db, _ = env
    enable_ai(client)
    case = case_with_docs(client)
    first = start(client, case["caseId"])
    second = start(client, case["caseId"])
    assert first.status_code == 202 and second.status_code == 202
    assert second.json()["jobId"] == first.json()["jobId"]
    with db.begin() as s:
        assert len(s.execute(select(Job)).scalars().all()) == 1


def test_job_fails_cleanly_when_the_documents_are_gone_before_it_runs(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    job_id = start(client, case["caseId"]).json()["jobId"]
    with db.begin() as s:
        s.execute(text("delete from document where case_id = :c"), {"c": case["caseId"]})
    extractor = RecordedExtractor(RECORDED)
    run_worker(db, settings, extractor)
    job = client.get(f"/v1/jobs/{job_id}").json()
    assert (job["status"], job["failureReason"]) == ("failed", "no_documents")
    assert extractor.calls == 0


# --- R-02: the quoted text must state the value as a whole token ---------------------------------


def _output(key: str, raw: str, quote: str):
    from app.extraction.provider import ExtractionOutput, RawValue, Usage

    return ExtractionOutput([RawValue(key, raw, 1, quote, 0.9)], [], Usage(1, 0, Decimal("0")))


def _validated(role: str, key: str, raw: str, quote: str) -> dict[str, Any]:
    from app.extraction import validate

    out = validate.validate(role, _output(key, raw, quote), [quote], 1)
    return {k: v for k, v in out}


@pytest.mark.parametrize(
    ("raw", "quote"),
    [
        ("10", "Quantity 100"),
        ("1", "Quantity 11"),
        ("5", "Order 2025"),
        ("100", "Quantity 1000"),
        ("12", "Quantity 12.5"),
        ("5", "Quantity 12.5"),
        ("100", "Quantity 0.100"),
        ("100", "Quantity 1,100"),
    ],
)
def test_r02_value_that_is_only_part_of_a_number_in_the_quote_is_unresolved(raw, quote) -> None:
    assert _validated("po", "line.L1.quantity", raw, quote)["po.line.L1.quantity"] is None


@pytest.mark.parametrize(
    ("raw", "quote"),
    [
        ("100", "Quantity: 100 units"),
        ("100", "100"),
        ("100", "Quantity 100."),
        ("100", "Qty (100)"),
        ("1000", "Quantity: 1,000 units"),
        ("1000", "Quantity: 1000 units"),
        ("12.5", "Quantity 12.5 kg"),
        ("1234567", "Total 1,234,567 pcs"),
        ("100", "Serial 1234567890123 qty 100"),  # a 13-digit token is not a quantity; skipped
    ],
)
def test_r02_whole_number_token_in_the_quote_is_accepted(raw, quote) -> None:
    value = _validated("po", "line.L1.quantity", raw, quote)["po.line.L1.quantity"]
    assert value is not None and value.quoted_text == quote


def test_r02_reference_must_be_a_whole_token_too() -> None:
    assert _validated("po", "poReference", "PO-10", "PO number: PO-100")["po.poReference"] is None
    assert (
        _validated("po", "poReference", "PO-100", "PO number: PO-100")["po.poReference"] is not None
    )


def test_r02_wrong_quantity_is_stored_unresolved_end_to_end(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    responses = json.loads(json.dumps(RECORDED))
    # the quote is on the page ("Quantity: 100 units") but does not state the claimed value 10
    responses["po"]["values"][1]["rawValue"] = "10"
    run_worker(db, settings, RecordedExtractor(responses))
    with db.begin() as s:
        cv = s.execute(
            select(ConfirmedValue).where(ConfirmedValue.field_key == "po.line.L1.quantity")
        ).scalar_one()
        assert (cv.status, cv.current_value) == ("unresolved", None)


# --- R-03: required fields the provider omitted are stored unresolved ----------------------------


def _responses_without(*, po_reference: bool = False, invoice_line: bool = False) -> dict[str, Any]:
    responses = json.loads(json.dumps(RECORDED))
    if po_reference:
        responses["po"]["values"] = [responses["po"]["values"][1]]
    if invoice_line:
        responses["invoice"]["values"] = [responses["invoice"]["values"][0]]
    return responses


def test_r03_omitted_reference_and_omitted_line_are_stored_unresolved(env) -> None:
    client, _, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    run_worker(
        db, settings, RecordedExtractor(_responses_without(po_reference=True, invoice_line=True))
    )
    with db.begin() as s:
        cvs = {v.field_key: v for v in s.execute(select(ConfirmedValue)).scalars()}
        evs = {e.field_key: e for e in s.execute(select(ExtractedValue)).scalars()}
    for key in ("po.poReference", "invoice.line.L1.quantity"):
        assert (cvs[key].status, cvs[key].current_value) == ("unresolved", None)
        assert (evs[key].status, evs[key].raw_value, evs[key].quoted_text) == (
            "unresolved",
            None,
            None,
        )
    assert cvs["po.line.L1.quantity"].status == "unconfirmed"
    assert cvs["invoice.poReference"].status == "unconfirmed"
    assert set(cvs) == {
        "po.poReference",
        "po.line.L1.quantity",
        "invoice.poReference",
        "invoice.line.L1.quantity",
    }


def test_r03_unreadable_line_placeholders_get_no_invented_counterpart() -> None:
    from app.extraction import service
    from app.extraction.provider import ExtractionOutput, Usage

    po = service._Source("d1", "po", 1, None)  # type: ignore[arg-type]
    inv = service._Source("d2", "invoice", 1, None)  # type: ignore[arg-type]
    out = ExtractionOutput([], [], Usage(1, 0, Decimal("0")))
    batches = [
        (po, out, [("po.poReference", None), ("po.line.unreadable-1.quantity", None)]),
        (inv, out, [("invoice.poReference", None)]),
    ]
    from app.extraction import validate

    validate.add_omitted_required(
        [(src.document_type, vals) for src, _, vals in batches]  # type: ignore[misc]
    )
    assert [k for k, _ in batches[1][2]] == ["invoice.poReference"]
    assert [k for k, _ in batches[0][2]] == ["po.poReference", "po.line.unreadable-1.quantity"]


# --- R-05: the confirmed-value lookup is tenant-scoped -------------------------------------------


def test_r05_confirmed_value_lookup_is_scoped_to_the_workspace(env) -> None:
    from app.extraction import service
    from app.platform.context import system_context

    client, ws_id, db, settings = env
    enable_ai(client)
    case = case_with_docs(client)
    start(client, case["caseId"])
    run_worker(db, settings, RecordedExtractor(RECORDED))
    with db.begin() as s:
        own = service._existing_confirmed(
            s, system_context(ws_id), case["caseId"], "po.line.L1.quantity"
        )
        other = service._existing_confirmed(
            s, system_context("another-workspace"), case["caseId"], "po.line.L1.quantity"
        )
        assert own is not None and other is None
