"""Pure scoring logic (FR14.3, NFR4): fabricated packs and runs, no I/O, no AI, no database."""

from __future__ import annotations

from pathlib import Path

import pytest

from evals.packs import ExpectedException, ExpectedValue, GroundTruth, Pack
from evals.run import ExceptionResult, PackRun, Usage, ValueResult
from evals.score import score_pack


def pack(values=(), exceptions=(), abstentions=()) -> Pack:
    return Pack(
        pack_id="pkTT-test",
        scenario="quantity-mismatch",
        language="english",
        folder=Path("/nowhere"),
        documents=(),
        ground_truth=GroundTruth(
            values=tuple(ExpectedValue(k, v) for k, v in values),
            expected_exceptions=tuple(
                ExpectedException(rule, outcome, line) for rule, outcome, line in exceptions
            ),
            abstention_expected=tuple(abstentions),
        ),
    )


def run(values=(), exceptions=(), failed=None) -> PackRun:
    return PackRun(
        pack_id="pkTT-test",
        case_id="c1",
        extraction_failed=failed,
        values=tuple(ValueResult(k, status, v) for k, status, v in values),
        exceptions=tuple(
            ExceptionResult(rule, outcome, line, has_stmt)
            for rule, outcome, line, has_stmt in exceptions
        ),
        usage=Usage(calls=1, tokens=100, estimated_cost="0.01"),
        elapsed_seconds=0.5,
    )


def test_a_correctly_extracted_field_counts_as_correct() -> None:
    p = pack(values=[("po.poReference", "PO-1")])
    r = run(values=[("po.poReference", "confirmed", "PO-1")])
    score = score_pack(p, r)
    assert (score.fields.total, score.fields.correct, score.fields.wrong) == (1, 1, 0)


def test_a_wrong_value_counts_as_wrong_not_as_an_abstention() -> None:
    p = pack(values=[("po.poReference", "PO-1")])
    r = run(values=[("po.poReference", "confirmed", "PO-2")])
    score = score_pack(p, r)
    assert (score.fields.correct, score.fields.wrong, score.fields.wrongly_abstained) == (0, 1, 0)


def test_unresolved_on_an_expected_value_is_a_wrong_abstention() -> None:
    p = pack(values=[("po.poReference", "PO-1")])
    r = run(values=[("po.poReference", "unresolved", None)])
    score = score_pack(p, r)
    assert score.fields.wrongly_abstained == 1


def test_a_field_with_no_result_at_all_is_a_wrong_abstention() -> None:
    p = pack(values=[("po.poReference", "PO-1")])
    r = run(values=[])
    score = score_pack(p, r)
    assert score.fields.wrongly_abstained == 1


def test_correct_abstention_on_an_expected_abstention() -> None:
    p = pack(abstentions=["receipt.grnNumber"])
    r = run(values=[("receipt.grnNumber", "unresolved", None)])
    score = score_pack(p, r)
    assert (score.fields.abstentions_total, score.fields.abstentions_correct) == (1, 1)


def test_guessing_instead_of_abstaining_is_a_missed_abstention() -> None:
    p = pack(abstentions=["receipt.grnNumber"])
    r = run(values=[("receipt.grnNumber", "confirmed", "GRN-1")])
    score = score_pack(p, r)
    assert score.fields.abstentions_missed == 1


def test_exception_precision_and_recall_on_a_partial_match() -> None:
    p = pack(
        exceptions=[
            ("PO_INVOICE_QUANTITY", "fail", "L1"),
            ("PO_INVOICE_TOTAL", "fail", None),
        ]
    )
    r = run(
        exceptions=[
            ("PO_INVOICE_QUANTITY", "fail", "L1", True),  # true positive
            ("DATE_PO_VALIDITY", "fail", None, True),  # false positive
        ]
    )
    score = score_pack(p, r)
    assert score.exceptions.true_positive == 1
    assert score.exceptions.false_positive == 1
    assert score.exceptions.false_negative == 1  # PO_INVOICE_TOTAL was never raised
    assert score.exceptions.precision == pytest.approx(0.5)
    assert score.exceptions.recall == pytest.approx(0.5)


def test_exception_precision_and_recall_are_perfect_on_a_clean_pack() -> None:
    p, r = pack(), run()
    score = score_pack(p, r)
    assert (score.exceptions.precision, score.exceptions.recall) == (1.0, 1.0)


def test_exception_precision_is_none_when_nothing_detected_but_something_was_expected() -> None:
    p = pack(exceptions=[("PO_INVOICE_QUANTITY", "fail", "L1")])
    r = run()
    score = score_pack(p, r)
    assert score.exceptions.precision is None  # nothing to divide by; recall is defined (0)
    assert score.exceptions.recall == 0.0


def test_cannot_determine_abstention_is_scored_separately_from_presence() -> None:
    p = pack(exceptions=[("INVOICE_RECEIPT_QUANTITY", "cannot-determine", "L1")])
    # detected at the right rule/line, but as a confident "fail" rather than an abstention
    r = run(exceptions=[("INVOICE_RECEIPT_QUANTITY", "fail", "L1", True)])
    score = score_pack(p, r)
    assert score.exceptions.true_positive == 1  # rule/line matched
    assert (score.exceptions.abstain_expected, score.exceptions.abstain_matched) == (1, 0)


def test_evidence_coverage_counts_exceptions_with_a_cited_statement() -> None:
    p = pack(exceptions=[("PO_INVOICE_QUANTITY", "fail", "L1")])
    r = run(exceptions=[("PO_INVOICE_QUANTITY", "fail", "L1", False)])
    score = score_pack(p, r)
    assert (score.exceptions_raised, score.exceptions_cited) == (1, 0)


def test_a_failed_extraction_scores_nothing() -> None:
    p = pack(values=[("po.poReference", "PO-1")])
    r = run(failed="provider_timeout")
    score = score_pack(p, r)
    assert score.extraction_failed == "provider_timeout"
    assert score.fields is None and score.exceptions is None
    assert (score.exceptions_raised, score.exceptions_cited) == (0, 0)
