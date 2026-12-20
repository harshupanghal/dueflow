"""Scores one pack's run against its ground truth (FR14.3, NFR4). Pure: no I/O, no AI.

"Critical-field accuracy" is exact string match against the canonical form the app itself stores
(``app.rules.fields.canonical_value``), per FR14.3. Abstention is scored separately from a wrong
value: abstaining on a field no one expected an abstention on is as much a finding as guessing on one
nobody expected a guess on.
"""

from __future__ import annotations

from dataclasses import dataclass

from evals.packs import Pack
from evals.run import PackRun


@dataclass(frozen=True)
class FieldScore:
    total: int
    correct: int
    wrong: int
    wrongly_abstained: int  # expected a value, got "unresolved"
    abstentions_total: int
    abstentions_correct: int
    abstentions_missed: int  # expected "unresolved", got a (possibly wrong) guess


@dataclass(frozen=True)
class ExceptionScore:
    expected: int
    detected: int
    true_positive: int
    false_positive: int
    false_negative: int
    abstain_expected: int  # expected exceptions whose outcome is "cannot-determine"
    abstain_matched: int  # of those, detected at the same rule/line with that same outcome

    @property
    def precision(self) -> float | None:
        if self.detected == 0:
            return None if self.expected else 1.0
        return self.true_positive / self.detected

    @property
    def recall(self) -> float | None:
        if self.expected == 0:
            return None if self.detected else 1.0
        return self.true_positive / self.expected


@dataclass(frozen=True)
class PackScore:
    pack_id: str
    language: str
    scenario: str
    extraction_failed: str | None
    fields: FieldScore | None
    exceptions: ExceptionScore | None
    exceptions_raised: int  # all exceptions created, whatever the ground truth expected
    exceptions_cited: int  # of those, the ones with >=1 cited statement
    calls: int
    tokens: int
    estimated_cost: str
    elapsed_seconds: float


def _field_score(pack: Pack, run: PackRun) -> FieldScore:
    by_key = {v.field_key: v for v in run.values}
    abstained_keys = set(pack.ground_truth.abstention_expected)
    total = correct = wrong = wrongly_abstained = 0
    for expected in pack.ground_truth.values:
        got = by_key.get(expected.field_key)
        total += 1
        if got is None or got.status == "unresolved":
            wrongly_abstained += 1
        elif got.proposed_value == expected.expected:
            correct += 1
        else:
            wrong += 1
    abst_total = abst_correct = abst_missed = 0
    for key in abstained_keys:
        got = by_key.get(key)
        abst_total += 1
        if got is not None and got.status == "unresolved":
            abst_correct += 1
        else:
            abst_missed += 1
    return FieldScore(
        total, correct, wrong, wrongly_abstained, abst_total, abst_correct, abst_missed
    )


def _exception_score(pack: Pack, run: PackRun) -> ExceptionScore:
    expected = {(e.rule_id, e.line_ref) for e in pack.ground_truth.expected_exceptions}
    detected = {(e.rule_id, e.line_ref) for e in run.exceptions}
    tp = expected & detected
    detected_outcomes = {(e.rule_id, e.line_ref): e.outcome for e in run.exceptions}
    abstain_expected = [
        e for e in pack.ground_truth.expected_exceptions if e.outcome == "cannot-determine"
    ]
    abstain_matched = sum(
        1
        for e in abstain_expected
        if detected_outcomes.get((e.rule_id, e.line_ref)) == "cannot-determine"
    )
    return ExceptionScore(
        len(expected),
        len(detected),
        len(tp),
        len(detected - tp),
        len(expected - tp),
        len(abstain_expected),
        abstain_matched,
    )


def score_pack(pack: Pack, run: PackRun) -> PackScore:
    fields = None if run.extraction_failed else _field_score(pack, run)
    exceptions = None if run.extraction_failed else _exception_score(pack, run)
    return PackScore(
        pack_id=pack.pack_id,
        language=pack.language,
        scenario=pack.scenario,
        extraction_failed=run.extraction_failed,
        fields=fields,
        exceptions=exceptions,
        exceptions_raised=len(run.exceptions),
        exceptions_cited=sum(1 for e in run.exceptions if e.has_statement),
        calls=run.usage.calls,
        tokens=run.usage.tokens,
        estimated_cost=run.usage.estimated_cost,
        elapsed_seconds=run.elapsed_seconds,
    )
