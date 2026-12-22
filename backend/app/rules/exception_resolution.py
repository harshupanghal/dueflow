"""A person resolves an exception, or reopens it (closes the Detect -> Coordinate loop).

Lives in ``rules`` beside the check run, like ``approval`` it uses both ``case`` and ``exceptions``,
which must not import each other.

Before this, an exception only ever moved ``open`` -> ``addressed``, automatically, when an
approved message citing it was sent; "addressed" does not mean the buyer agreed. A person now
records how it actually ended: the buyer accepted it, the invoice was corrected, or it was not an
issue after all, with an optional note. Nothing is sent and the case state does not change.

Refused while a message waits for approval (the approver must see the exceptions as they were
when approval was requested) and on a closed case (reopen the case first). Reopening returns the
exception to ``open``: whether a follow-up was sent stays visible in the case history.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.case.allowed import allowed_actions
from app.exceptions.service import resolution_view
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, transition_refused, validation_failed
from app.platform.models import Case, CaseException
from app.platform.models.checks import PERSON_OUTCOMES

NOTE_MAX = 500
_OUTCOME_WORDS = {
    "buyer-accepted": "buyer accepted",
    "invoice-corrected": "invoice corrected",
    "not-an-issue": "not an issue",
}


def _load(session: Session, ctx: WorkspaceContext, exception_id: str) -> tuple[CaseException, Case]:
    repo = scoped(session, ctx, CaseException, "exception_id")
    case_id = repo.require(exception_id, what="The exception").case_id
    # The case is locked before its exception, the same order the send flow uses.
    case = case_service.get_case(session, ctx, case_id, for_update=True)
    if "resolve-exception" not in allowed_actions(case, ctx.role):
        raise transition_refused("exception_not_resolvable", case.state)
    return repo.require(exception_id, for_update=True, what="The exception"), case


def resolve(
    session: Session,
    ctx: WorkspaceContext,
    exception_id: str,
    outcome: str,
    note: str | None,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    if outcome not in PERSON_OUTCOMES:
        raise validation_failed("outcome", "Choose how the exception was resolved.")
    text = (note or "").strip()
    if len(text) > NOTE_MAX:
        raise validation_failed("note", f"Keep the note to {NOTE_MAX} characters.")
    exc, case = _load(session, ctx, exception_id)
    if (
        exc.status == "resolved"
        and exc.resolution_outcome == outcome
        and (exc.resolution_note or "") == text
    ):
        return {
            "exceptionId": exc.exception_id,
            **resolution_view(exc),
        }  # the same resolution again changes nothing
    exc.status = "resolved"
    exc.resolution_outcome = outcome
    exc.resolution_note = text or None
    exc.resolved_by = ctx.user_id
    exc.resolved_at = now()
    record(
        session, ctx, "exception-resolved", case_id=case.case_id,
        ref=("exception", exc.exception_id), now=now,
    )  # fmt: skip
    case_service.add_timeline(
        session, ctx, case, "exception",
        f"Exception resolved ({_OUTCOME_WORDS[outcome]}): {exc.issue}", now=now,
    )  # fmt: skip
    session.flush()
    return {"exceptionId": exc.exception_id, **resolution_view(exc)}


def reopen(
    session: Session, ctx: WorkspaceContext, exception_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    exc, case = _load(session, ctx, exception_id)
    if exc.status != "resolved":
        raise conflict("not_resolved", "Only a resolved exception can be reopened.")
    exc.status = "open"
    exc.resolution_outcome = None
    exc.resolution_note = None
    exc.resolved_by = None
    exc.resolved_at = None
    record(
        session, ctx, "exception-reopened", case_id=case.case_id,
        ref=("exception", exc.exception_id), now=now,
    )  # fmt: skip
    case_service.add_timeline(
        session, ctx, case, "exception", f"Exception reopened: {exc.issue}", now=now
    )
    session.flush()
    return {"exceptionId": exc.exception_id, **resolution_view(exc)}
