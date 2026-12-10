"""The background job that suggests a type for each unclassified reply of a case (C9).

Same gate as extraction: nothing is sent unless the workspace's AI processing is on.
"""

from __future__ import annotations

from collections.abc import Callable

from sqlalchemy.orm import Session

from app.case import replies
from app.extraction.provider import AiError, AiExtractor, AiGateProof
from app.platform import jobs
from app.platform.context import Clock, WorkspaceContext, system_context, utc_now
from app.platform.db import Database
from app.platform.job_types import JobContext, JobFailure
from app.platform.models import Workspace

KIND = "reply-classification"


def enqueue_if_on(
    session: Session, ctx: WorkspaceContext, case_id: str, *, now: Clock = utc_now
) -> dict[str, object] | None:
    """The job view, or ``None`` when AI processing is off (a person classifies by hand)."""
    workspace = session.get(Workspace, ctx.workspace_id)
    if workspace is None or not workspace.ai_processing_enabled:
        return None
    return jobs.job_view(jobs.enqueue(session, ctx, case_id, kind=KIND, now=now))


def make_handler(
    db: Database, extractor: AiExtractor | None, now: Clock = utc_now
) -> Callable[[JobContext], None]:
    def run(context: JobContext) -> None:
        job = context.claimed
        ctx = system_context(job.workspace_id)
        with db.begin() as session:
            waiting = [
                (r.reply_id, r.text)
                for r in replies.list_replies(session, ctx, job.case_id)
                if r.status == "none"
            ]
        failure: str | None = None
        for reply_id, text in waiting:
            label: str | None = None
            with db.begin() as session:
                workspace = session.get(Workspace, ctx.workspace_id)
                allowed = workspace is not None and workspace.ai_processing_enabled
            if not allowed:
                failure = "ai_processing_off"
            elif extractor is None:
                failure = "provider_unavailable"
            else:
                try:
                    proof = AiGateProof(ctx.workspace_id, now())
                    label = extractor.classify_reply(proof, text)
                except AiError as exc:
                    failure = f"provider_{exc.kind}"
            with db.begin() as session:
                replies.propose(replies.get_reply(session, ctx, job.case_id, reply_id), label)
        if failure:
            raise JobFailure(failure)

    return run
