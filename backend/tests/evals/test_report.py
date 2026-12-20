"""Aggregation and rendering of the NFR4 report, over fabricated PackScore rows. Pure."""

from __future__ import annotations

from evals.report import build_report, render_markdown
from evals.score import ExceptionScore, FieldScore, PackScore


def score(
    pack_id="pk01",
    language="english",
    scenario="clean-match",
    failed=None,
    field=(10, 10, 0, 0, 0, 0, 0),
    exc=(0, 0, 0, 0, 0, 0, 0),
    raised=0,
    cited=0,
) -> PackScore:
    return PackScore(
        pack_id=pack_id,
        language=language,
        scenario=scenario,
        extraction_failed=failed,
        fields=None if failed else FieldScore(*field),
        exceptions=None if failed else ExceptionScore(*exc),
        exceptions_raised=raised,
        exceptions_cited=cited,
        calls=1,
        tokens=100,
        estimated_cost="0.01",
        elapsed_seconds=1.0,
    )


def test_hindi_packs_are_summarised_apart_from_the_rest() -> None:
    report = build_report(
        [
            score(pack_id="pk09", language="hindi"),
            score(pack_id="pk01", language="english"),
            score(pack_id="pk07", language="mixed"),
        ]
    )
    assert report.hindi.pack_count == 1
    assert report.non_hindi.pack_count == 2  # english and mixed both count as non-Hindi
    assert report.overall.pack_count == 3


def test_field_accuracy_aggregates_across_packs_not_as_an_average_of_ratios() -> None:
    # pack A: 1/1 correct; pack B: 0/9 correct. A simple average of ratios would say 50%.
    report = build_report(
        [
            score(pack_id="a", field=(1, 1, 0, 0, 0, 0, 0)),
            score(pack_id="b", field=(9, 0, 9, 0, 0, 0, 0)),
        ]
    )
    assert report.overall.field_accuracy == 0.1  # 1 correct of 10 total


def test_a_failed_pack_is_listed_but_excluded_from_the_aggregates() -> None:
    report = build_report(
        [
            score(pack_id="ok", field=(2, 2, 0, 0, 0, 0, 0)),
            score(pack_id="bad", failed="provider_timeout"),
        ]
    )
    assert report.overall.failed == ("bad",)
    assert report.overall.field_total == 2  # the failed pack contributes nothing


def test_group_summary_computed_properties() -> None:
    report = build_report(
        [
            score(
                field=(4, 3, 1, 0, 2, 1, 1),
                exc=(2, 2, 1, 1, 1, 1, 1),
                raised=3,
                cited=2,
            )
        ]
    )
    g = report.overall
    assert g.field_accuracy == 0.75
    assert g.abstention_accuracy == 0.5
    assert g.exception_precision == 0.5
    assert g.exception_recall == 0.5
    assert g.cannot_determine_accuracy == 1.0
    assert round(g.evidence_coverage, 4) == round(2 / 3, 4)


def test_markdown_report_names_the_gates_and_lists_every_pack() -> None:
    report = build_report(
        [
            score(pack_id="pk01", field=(1, 1, 0, 0, 0, 0, 0)),
            score(pack_id="pk09", language="hindi"),
        ]
    )
    text = render_markdown(report)
    assert "Critical-field accuracy" in text
    assert "Exception precision" in text
    assert "Evidence coverage" in text
    assert "0 (guaranteed by harness design" in text
    assert "pk01" in text and "pk09" in text
    assert "## Hindi" in text and "## non-Hindi" in text


def test_a_group_with_nothing_to_measure_reports_not_applicable_not_a_false_pass() -> None:
    text = render_markdown(build_report([]))
    assert "n/a" in text
