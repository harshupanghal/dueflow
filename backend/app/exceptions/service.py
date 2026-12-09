"""ExceptionDiagnosis (thin, BR6.1 to BR6.3): one exception per non-pass result, from a fixed template.

No AI writes any of this in U1. A statement is stored only with a source (a document, page and the
quoted words of the extracted proposal); a value typed by hand has no extracted source, so the
statement is dropped and the field is listed under ``unknowns`` instead.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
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

ISSUE_TEMPLATE = "Invoice quantity differs from PO quantity for line {line_ref}"
NEXT_STEP_TEMPLATE = "Ask the buyer to confirm the correct quantity for line {line_ref}"
STATEMENT_TEMPLATE = (
    "Invoice line {line_ref} states quantity {invoice_quantity}; "
    "PO line {line_ref} states quantity {po_quantity}."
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
        if result.outcome == "fail":
            po_key, inv_key = f"po.line.{line_ref}.quantity", f"invoice.line.{line_ref}.quantity"
            sources = {
                key: _source_of(session, ctx, case.case_id, key) for key in (inv_key, po_key)
            }
            unknowns += [key for key, src in sources.items() if src is None]
            statement_sources = [src for src in sources.values() if src is not None]
            if len(statement_sources) < 2:
                statement_sources = []  # a statement needs both sources, or it is not stored (BR6.2)
        exc = CaseException(
            exception_id=new_id(),
            workspace_id=ctx.workspace_id,
            case_id=case.case_id,
            check_result_id=result.check_result_id,
            issue=ISSUE_TEMPLATE.format(line_ref=line_ref)[:200],
            compared_values=dict(result.compared_values),
            unknowns=unknowns,
            not_verified=list(NOT_VERIFIED),
            likely_owner="to be determined",
            next_step=NEXT_STEP_TEMPLATE.format(line_ref=line_ref)[:200],
            created_at=now(),
        )
        session.add(exc)
        session.flush()
        if statement_sources:
            text = STATEMENT_TEMPLATE.format(
                line_ref=line_ref,
                invoice_quantity=result.compared_values["invoiceQuantity"],
                po_quantity=result.compared_values["poQuantity"],
            )
            session.add(
                ExplanationStatement(
                    statement_id=new_id(),
                    exception_id=exc.exception_id,
                    text=text[:400],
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
                "lineRef": result.line_ref,
                "issue": exc.issue,
                "comparedValues": exc.compared_values,
                "unknowns": exc.unknowns,
                "statements": [{"text": st.text, "sources": st.source_refs} for st in statements],
                "notVerified": exc.not_verified,
                "likelyOwner": exc.likely_owner,
                "nextStep": exc.next_step,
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
