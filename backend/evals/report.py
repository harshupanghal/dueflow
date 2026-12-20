"""Aggregates pack scores into the NFR4 report. Pure: no I/O, no AI.

Hindi results are kept apart from the rest, as NFR4 requires; the 95% field-accuracy gate is not
applied to them. Evaluation results here are never mixed into test coverage (``team.md``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from evals.score import PackScore

FIELD_ACCURACY_GATE = 0.95
EXCEPTION_PRECISION_GATE = 0.90
EVIDENCE_COVERAGE_GATE = 1.0


@dataclass(frozen=True)
class GroupSummary:
    label: str
    pack_count: int
    failed: tuple[str, ...]
    field_total: int
    field_correct: int
    abstention_total: int
    abstention_correct: int
    exception_expected: int
    exception_detected: int
    exception_tp: int
    exception_fp: int
    exception_fn: int
    abstain_expected: int
    abstain_matched: int
    exceptions_raised: int
    exceptions_cited: int
    calls: int
    tokens: int
    estimated_cost: Decimal
    elapsed_seconds: float

    @property
    def field_accuracy(self) -> float | None:
        return self.field_correct / self.field_total if self.field_total else None

    @property
    def abstention_accuracy(self) -> float | None:
        return self.abstention_correct / self.abstention_total if self.abstention_total else None

    @property
    def exception_precision(self) -> float | None:
        if self.exception_detected == 0:
            return None if self.exception_expected else 1.0
        return self.exception_tp / self.exception_detected

    @property
    def exception_recall(self) -> float | None:
        if self.exception_expected == 0:
            return None if self.exception_detected else 1.0
        return self.exception_tp / self.exception_expected

    @property
    def cannot_determine_accuracy(self) -> float | None:
        return self.abstain_matched / self.abstain_expected if self.abstain_expected else None

    @property
    def evidence_coverage(self) -> float | None:
        return self.exceptions_cited / self.exceptions_raised if self.exceptions_raised else None


@dataclass(frozen=True)
class EvalReport:
    scores: tuple[PackScore, ...]
    overall: GroupSummary
    non_hindi: GroupSummary
    hindi: GroupSummary


def _summarize(label: str, scores: list[PackScore]) -> GroupSummary:
    ok = [s for s in scores if s.extraction_failed is None]
    return GroupSummary(
        label=label,
        pack_count=len(scores),
        failed=tuple(s.pack_id for s in scores if s.extraction_failed is not None),
        field_total=sum(s.fields.total for s in ok if s.fields),
        field_correct=sum(s.fields.correct for s in ok if s.fields),
        abstention_total=sum(s.fields.abstentions_total for s in ok if s.fields),
        abstention_correct=sum(s.fields.abstentions_correct for s in ok if s.fields),
        exception_expected=sum(s.exceptions.expected for s in ok if s.exceptions),
        exception_detected=sum(s.exceptions.detected for s in ok if s.exceptions),
        exception_tp=sum(s.exceptions.true_positive for s in ok if s.exceptions),
        exception_fp=sum(s.exceptions.false_positive for s in ok if s.exceptions),
        exception_fn=sum(s.exceptions.false_negative for s in ok if s.exceptions),
        abstain_expected=sum(s.exceptions.abstain_expected for s in ok if s.exceptions),
        abstain_matched=sum(s.exceptions.abstain_matched for s in ok if s.exceptions),
        exceptions_raised=sum(s.exceptions_raised for s in scores),
        exceptions_cited=sum(s.exceptions_cited for s in scores),
        calls=sum(s.calls for s in scores),
        tokens=sum(s.tokens for s in scores),
        estimated_cost=sum((Decimal(s.estimated_cost) for s in scores), start=Decimal("0")),
        elapsed_seconds=sum(s.elapsed_seconds for s in scores),
    )


def build_report(scores: list[PackScore]) -> EvalReport:
    hindi = [s for s in scores if s.language == "hindi"]
    non_hindi = [s for s in scores if s.language != "hindi"]
    return EvalReport(
        scores=tuple(scores),
        overall=_summarize("overall", scores),
        non_hindi=_summarize("non-Hindi", non_hindi),
        hindi=_summarize("Hindi", hindi),
    )


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _gate_line(label: str, value: float | None, gate: float, *, gated: bool = True) -> str:
    if not gated:
        return f"- {label}: {_pct(value)} (not gated)"
    if value is None:
        return f"- {label}: n/a (nothing to measure)"
    status = "PASS" if value >= gate else "FAIL"
    return f"- {label}: {value:.1%}, gate {gate:.0%} — **{status}**"


def render_markdown(report: EvalReport) -> str:
    lines = ["# Evaluation report (FR14.3, NFR4)", ""]
    for group, gated in ((report.non_hindi, True), (report.hindi, False)):
        lines += [f"## {group.label} ({group.pack_count} packs)", ""]
        if group.failed:
            lines.append(f"- Extraction failed for: {', '.join(group.failed)}")
        lines += [
            _gate_line(
                "Critical-field accuracy", group.field_accuracy, FIELD_ACCURACY_GATE, gated=gated
            ),
            _gate_line(
                "Exception precision",
                group.exception_precision,
                EXCEPTION_PRECISION_GATE,
                gated=gated,
            ),
            f"- Exception recall: {_pct(group.exception_recall)} (not gated by NFR4, reported for context)",
            _gate_line(
                "Evidence coverage", group.evidence_coverage, EVIDENCE_COVERAGE_GATE, gated=gated
            ),
            f"- Abstention on incomplete/contradictory evidence: {_pct(group.abstention_accuracy)} "
            f"(field-level), {_pct(group.cannot_determine_accuracy)} (exception-level)",
            "- Automatic outbound messages: 0 (guaranteed by harness design, not computed)",
            f"- Cost and time: {group.calls} AI calls, {group.tokens} tokens, "
            f"₹{group.estimated_cost} estimated, {group.elapsed_seconds:.1f}s wall time",
            "",
        ]
    lines.append("## Per-pack detail")
    lines.append("")
    lines.append(
        "| pack | language | scenario | field accuracy | exc. precision | exc. recall | status |"
    )
    lines.append("|---|---|---|---|---|---|---|")
    for s in report.scores:
        if s.extraction_failed:
            lines.append(
                f"| {s.pack_id} | {s.language} | {s.scenario} | - | - | - | failed: {s.extraction_failed} |"
            )
            continue
        acc = s.fields.correct / s.fields.total if s.fields and s.fields.total else None
        lines.append(
            f"| {s.pack_id} | {s.language} | {s.scenario} | {_pct(acc)} | "
            f"{_pct(s.exceptions.precision if s.exceptions else None)} | "
            f"{_pct(s.exceptions.recall if s.exceptions else None)} | ran |"
        )
    return "\n".join(lines) + "\n"
