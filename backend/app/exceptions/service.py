"""ExceptionDiagnosis (thin, BR6.1 to BR6.3): one exception per non-pass result, from a fixed template.

No AI writes any of this in U1. A statement is stored only with a source (a document, page and the
quoted words of the extracted proposal); a value typed by hand has no extracted source, so the
statement is dropped and the field is listed under ``unknowns`` instead.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.exceptions.wording import classify, explain
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.models import (
    Case,
    CaseException,
    CheckResult,
    CheckRun,
    ConfirmedValue,
    ExplanationStatement,
    ExtractedValue,
)

NOT_VERIFIED = ["buyer-receipt-status"]  # BR6.3: no receipt document type is accepted in U1


def _source_of(
    session: Session, ctx: WorkspaceContext, case_id: str, field_key: str
) -> dict[str, Any] | None:
    cv = session.execute(
        select(ConfirmedValue).where(
            ConfirmedValue.workspace_id == ctx.workspace_id,
            ConfirmedValue.case_id == case_id,
            ConfirmedValue.field_key == field_key,
        )
    ).scalar_one_or_none()
    if cv is None or cv.extracted_value_id is None:
        return None
    ev = session.get(ExtractedValue, cv.extracted_value_id)
    if ev is None or ev.page is None or ev.quoted_text is None:
        return None
    source: dict[str, Any] = {
        "documentId": ev.source_document_id,
        "page": ev.page,
        "quotedText": ev.quoted_text,
    }
    if ev.location is not None:  # C1: location is a string when present, never null
        source["location"] = ev.location
    return source


def create_for_run(
    session: Session,
    ctx: WorkspaceContext,
    case: Case,
    results: list[CheckResult],
    input_keys: Callable[[str, str | None], list[str]],
    *,
    now: Clock = utc_now,
) -> list[CaseException]:
    """Create one exception per result that is not a pass, with a cited statement when sources exist."""
    created: list[CaseException] = []
    for result in results:
        if result.outcome == "pass":
            continue
        line_ref = result.line_ref or ""
        unknowns = list(result.missing_items)
        statement_sources: list[dict[str, Any]] = []
        conflict = "emailQuantity" in result.compared_values
        if result.outcome in ("fail", "review") or conflict:
            rule = "EMAIL_CONFLICT" if conflict else result.rule_id
            keys = input_keys(rule, result.line_ref)
            sources = {key: _source_of(session, ctx, case.case_id, key) for key in keys}
            unknowns += [key for key, src in sources.items() if src is None]
            statement_sources = [src for src in sources.values() if src is not None]
            if len(statement_sources) < len(keys):
                statement_sources = []  # every compared value needs its source (BR6.2)
        wording = explain(result.rule_id, line_ref, result.compared_values)
        classification = classify(result.rule_id, result.compared_values)
        uncertainty = (
            "cannot-determine"
            if result.outcome == "cannot-determine"
            else "incomplete-evidence"
            if unknowns
            else "confirmed"
        )
        exc = CaseException(
            exception_id=new_id(),
            workspace_id=ctx.workspace_id,
            case_id=case.case_id,
            check_result_id=result.check_result_id,
            issue=wording.issue[:200],
            compared_values=dict(result.compared_values),
            unknowns=unknowns,
            not_verified=list(NOT_VERIFIED),
            likely_owner=classification.likely_owner,
            next_step=wording.next_step[:200],
            category=classification.category,
            severity=classification.severity,
            uncertainty=uncertainty,
            status="open",
            resolution_outcome=None,
            created_at=now(),
        )
        session.add(exc)
        session.flush()
        if statement_sources:
            session.add(
                ExplanationStatement(
                    statement_id=new_id(),
                    exception_id=exc.exception_id,
                    text=wording.statement[:400],
                    source_refs=statement_sources,
                )
            )
        record(
            session,
            ctx,
            "exception-created",
            case_id=case.case_id,
            ref=("exception", exc.exception_id),
            now=now,
        )
        created.append(exc)
    session.flush()
    return created


def latest_run(session: Session, ctx: WorkspaceContext, case_id: str) -> CheckRun | None:
    stmt = (
        select(CheckRun)
        .where(CheckRun.workspace_id == ctx.workspace_id, CheckRun.case_id == case_id)
        .order_by(CheckRun.ran_at.desc(), CheckRun.check_run_id.desc())
        .limit(1)
    )
    return session.execute(stmt).scalar_one_or_none()


def latest_exceptions(session: Session, ctx: WorkspaceContext) -> dict[str, list[CaseException]]:
    """Exceptions of each case's last check run, by case id; an earlier run's no longer count."""
    last_runs = (
        select(CheckRun.check_run_id)
        .distinct(CheckRun.case_id)
        .where(CheckRun.workspace_id == ctx.workspace_id)
        .order_by(CheckRun.case_id, CheckRun.ran_at.desc(), CheckRun.check_run_id.desc())
    )
    rows = session.execute(
        select(CaseException)
        .join(CheckResult, CheckResult.check_result_id == CaseException.check_result_id)
        .where(
            CaseException.workspace_id == ctx.workspace_id,
            CheckResult.check_run_id.in_(last_runs),
        )
        .order_by(CaseException.created_at, CaseException.exception_id)
    ).scalars()
    found: dict[str, list[CaseException]] = defaultdict(list)
    for exception in rows:
        found[exception.case_id].append(exception)
    return found


def checked_cases(session: Session, ctx: WorkspaceContext) -> set[str]:
    """Ids of the cases whose invoice checks ran at least once."""
    ran = select(CheckRun.case_id).where(CheckRun.workspace_id == ctx.workspace_id).distinct()
    return set(session.execute(ran).scalars())


def resolution_view(exc: CaseException) -> dict[str, Any]:
    """Where an exception stands, and who resolved it, when and how, while it is resolved."""
    body: dict[str, Any] = {"status": exc.status}
    if exc.resolution_outcome:
        body["resolutionOutcome"] = exc.resolution_outcome
    if exc.status == "resolved" and exc.resolved_at is not None:
        body["resolvedBy"] = exc.resolved_by
        body["resolvedAt"] = exc.resolved_at.isoformat()
        if exc.resolution_note:
            body["resolutionNote"] = exc.resolution_note
    return body


def exceptions_view(session: Session, ctx: WorkspaceContext, case: Case) -> list[dict[str, Any]]:
    """Exceptions of the case's checks with statements and the derived stale flag (BR5.4)."""
    rows = session.execute(
        select(CaseException, CheckResult, CheckRun)
        .join(CheckResult, CheckResult.check_result_id == CaseException.check_result_id)
        .join(CheckRun, CheckRun.check_run_id == CheckResult.check_run_id)
        .where(
            CaseException.workspace_id == ctx.workspace_id, CaseException.case_id == case.case_id
        )
        .order_by(CaseException.created_at, CaseException.exception_id)
    ).all()
    items: list[dict[str, Any]] = []
    for exc, result, run in rows:
        statements = session.execute(
            select(ExplanationStatement).where(
                ExplanationStatement.exception_id == exc.exception_id
            )
        ).scalars()
        items.append(
            {
                "exceptionId": exc.exception_id,
                "ruleId": result.rule_id,
                "outcome": result.outcome,
                **({"lineRef": result.line_ref} if result.line_ref else {}),
                "issue": exc.issue,
                "comparedValues": exc.compared_values,
                "unknowns": exc.unknowns,
                "statements": [{"text": st.text, "sources": st.source_refs} for st in statements],
                "notVerified": exc.not_verified,
                "likelyOwner": exc.likely_owner,
                "nextStep": exc.next_step,
                "category": exc.category,
                "severity": exc.severity,
                "uncertainty": exc.uncertainty,
                **resolution_view(exc),
                "stale": run.case_content_version < case.content_version,
            }
        )
    return items


def require_exceptions(
    session: Session, ctx: WorkspaceContext, case_id: str, exception_ids: list[str]
) -> list[CaseException]:
    repo = scoped(session, ctx, CaseException, "exception_id")
    found = [repo.require(i, what="The exception") for i in exception_ids]
    return [e for e in found if e.case_id == case_id]


def mark_addressed(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    exception_ids: list[str],
    *,
    now: Clock = utc_now,
) -> None:
    """An approved message citing these exceptions was sent: they are addressed, not resolved.

    "Addressed" only means the supplier has followed up; it does not mean the buyer accepted the
    explanation. A still-open exception can be cited again by a later draft.
    """
    for exc in require_exceptions(session, ctx, case_id, exception_ids):
        if exc.status == "addressed":
            continue
        exc.status = "addressed"
        exc.resolution_outcome = "follow-up-sent"
        record(
            session,
            ctx,
            "exception-addressed",
            case_id=case_id,
            ref=("exception", exc.exception_id),
            now=now,
        )
    session.flush()
