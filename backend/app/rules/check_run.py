"""Check run (BR5.1, BR5.3 to BR5.5): store a run, its results, its exceptions and the move to
checks-complete in one transaction. The rule itself is pure (``po_invoice_quantity``).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.case.transitions import TransitionRefused, target_state
from app.exceptions.service import create_for_run
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.errors import checks_blocked
from app.platform.models import Case, CaseException, CheckResult, CheckRun, ConfirmedValue
from app.rules import matching
from app.rules.full_checks import evaluate_all, input_keys
from app.values.line_matches import matches_for
from app.values.readiness import ValueState, assess

RULE_SET_VERSION = "full-2"


@dataclass(frozen=True)
class CheckOutput:
    run: CheckRun
    results: list[CheckResult]
    exceptions: list[CaseException]


def inputs_hash(values: list[ConfirmedValue], matches: Sequence[matching.Match] = ()) -> str:
    """SHA-256 of the sorted confirmed quantity inputs: equal inputs always give an equal hash."""
    pairs = sorted((v.field_key, v.current_value) for v in values if v.money_affecting)
    paired = [(m.po_line, m.invoice_line, m.delivery_line, m.status) for m in matches]
    data: object = [pairs, paired] if paired else pairs
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def is_stale(run: CheckRun, case: Case) -> bool:
    """A run is stale when the case content changed since it ran; found by comparing, never pushed."""
    return run.case_content_version < case.content_version


def run_checks(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    *,
    expected_case_version: int | None = None,
    now: Clock = utc_now,
) -> CheckOutput:
    """Run the rule set on the case's confirmed values (W8). All or nothing."""
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    try:
        target_state("complete-checks", case.state, case.send_marker)
    except TransitionRefused as exc:
        raise case_service.refusal_to_error(exc, case.state) from exc
    values = list(
        session.execute(
            select(ConfirmedValue).where(
                ConfirmedValue.workspace_id == ctx.workspace_id, ConfirmedValue.case_id == case_id
            )
        ).scalars()
    )
    matches = matches_for(session, ctx, case_id)
    readiness = assess(
        [ValueState(v.field_key, v.money_affecting, v.status) for v in values], matches
    )
    if not readiness.ready:
        raise checks_blocked(readiness.unconfirmed, readiness.unmatched)

    run = CheckRun(
        check_run_id=new_id(),
        workspace_id=ctx.workspace_id,
        case_id=case_id,
        rule_set_version=RULE_SET_VERSION,
        case_content_version=case.content_version,
        inputs_hash=inputs_hash(values, matches),
        ran_by=ctx.user_id or "",
        ran_at=now(),
    )
    session.add(run)
    session.flush()
    results: list[CheckResult] = []
    mapped = matching.apply({v.field_key: v.current_value for v in values}, matches)

    def printed_keys(rule_id: str, line_ref: str | None) -> list[str]:
        return [mapped.original(key) for key in input_keys(rule_id, line_ref)]

    for item in evaluate_all(mapped.values):
        result = CheckResult(
            check_result_id=new_id(),
            check_run_id=run.check_run_id,
            rule_id=item.rule_id,
            line_ref=item.line_ref or None,
            outcome=item.outcome,
            compared_values=item.compared_values,
            missing_items=[mapped.original(key) for key in item.missing_items],
        )
        session.add(result)
        results.append(result)
    session.flush()
    exceptions = create_for_run(session, ctx, case, results, printed_keys, now=now)
    version = case.version if expected_case_version is None else expected_case_version
    case_service.request_transition(session, ctx, case_id, "complete-checks", version, now=now)
    case_service.add_timeline(
        session, ctx, case, "checks-run", f"Check run {run.check_run_id}", now=now
    )
    record(session, ctx, "check-run", case_id=case_id, ref=("check_run", run.check_run_id), now=now)
    return CheckOutput(run, results, exceptions)


def run_view(run: CheckRun, results: list[CheckResult], case: Case) -> dict[str, Any]:
    return {
        "checkRunId": run.check_run_id,
        "ruleSetVersion": run.rule_set_version,
        "caseContentVersion": run.case_content_version,
        "stale": is_stale(run, case),
        "ranAt": run.ran_at.isoformat(),
        "results": [
            {
                "ruleId": r.rule_id,
                **({"lineRef": r.line_ref} if r.line_ref else {}),
                "outcome": r.outcome,
                "comparedValues": r.compared_values,
                "missingItems": r.missing_items,
            }
            for r in sorted(results, key=lambda x: (x.rule_id, x.line_ref or ""))
        ],
    }
