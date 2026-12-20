"""Integration test: evals.run + evals.score wired to the real app (FR14.3, U15).

A ``RecordedExtractor`` stands in for the live AI call, exactly as the U1 tests already use it
(``tests/u1/apihelp.py``), so this never needs ``AI_API_KEY``. It proves the harness itself —
upload, extraction, confirmation, line matching, checks, exceptions, scoring — is wired correctly;
it is not a re-test of extraction or the rule engine, which have their own tests.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from app.extraction.handler import build_handlers
from app.extraction.provider import RecordedExtractor
from app.platform.db import Database
from app.settings import Settings
from evals.packs import ExpectedException, ExpectedValue, GroundTruth, Pack, PackDocument
from evals.report import build_report
from evals.run import run_pack
from evals.score import score_pack
from tests.u1.apihelp import INVOICE_LINES, PO_LINES, build_pdf, recorded_responses, signed_in

pytestmark = pytest.mark.db


@pytest.fixture()
def pack(tmp_path: Path) -> Pack:
    """The U1 walking-skeleton scenario (PO qty 100, invoice qty 120) as an ``evals`` pack."""
    folder = tmp_path / "pk-eval-test"
    folder.mkdir()
    (folder / "po.pdf").write_bytes(build_pdf(PO_LINES))
    (folder / "invoice.pdf").write_bytes(build_pdf(INVOICE_LINES))
    return Pack(
        pack_id="pk-eval-test",
        scenario="quantity-mismatch",
        language="english",
        folder=folder,
        documents=(
            PackDocument("po.pdf", "po", "text-pdf"),
            PackDocument("invoice.pdf", "invoice", "text-pdf"),
        ),
        ground_truth=GroundTruth(
            values=(
                ExpectedValue("po.poReference", "PO-100"),
                ExpectedValue("po.line.L1.quantity", "100"),
                ExpectedValue("invoice.poReference", "PO-100"),
                ExpectedValue("invoice.line.L1.quantity", "120"),
            ),
            expected_exceptions=(ExpectedException("PO_INVOICE_QUANTITY", "fail", "L1"),),
            abstention_expected=(),
        ),
    )


@pytest.fixture()
def client(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    c, _, db = signed_in(settings, migrated_db, tmp_path, "owner@eval.example.test")
    r = c.put("/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v1"})
    assert r.status_code == 200, r.text
    return c, db


def test_run_pack_drives_a_clean_case_to_a_cited_quantity_exception(client, pack, settings) -> None:
    c, db = client
    handlers = build_handlers(settings, db, RecordedExtractor(recorded_responses()))
    run = run_pack(c, db, handlers, pack)
    assert run.extraction_failed is None
    assert {v.field_key: v.proposed_value for v in run.values} == {
        "po.poReference": "PO-100",
        "po.line.L1.quantity": "100",
        "invoice.poReference": "PO-100",
        "invoice.line.L1.quantity": "120",
    }
    (exc,) = run.exceptions
    assert (exc.rule_id, exc.outcome, exc.line_ref, exc.has_statement) == (
        "PO_INVOICE_QUANTITY",
        "fail",
        "L1",
        True,
    )
    assert run.usage.calls == 2  # one extraction call per document


def test_score_and_report_on_the_same_run_show_a_perfect_score(client, pack, settings) -> None:
    c, db = client
    handlers = build_handlers(settings, db, RecordedExtractor(recorded_responses()))
    run = run_pack(c, db, handlers, pack)
    score = score_pack(pack, run)
    assert (score.fields.total, score.fields.correct, score.fields.wrong) == (4, 4, 0)
    assert (score.exceptions.true_positive, score.exceptions.false_positive) == (1, 0)
    assert (
        score.exceptions.false_negative,
        score.exceptions.precision,
        score.exceptions.recall,
    ) == (
        0,
        1.0,
        1.0,
    )
    assert (score.exceptions_raised, score.exceptions_cited) == (1, 1)

    report = build_report([score])
    assert report.non_hindi.field_accuracy == 1.0
    assert report.non_hindi.exception_precision == 1.0
    assert report.non_hindi.evidence_coverage == 1.0
    assert report.hindi.pack_count == 0  # an English pack never lands in the Hindi group
