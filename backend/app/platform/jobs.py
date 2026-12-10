"""Database-backed job queue (NFR5.6, NFR5.7, NFR12.4).

A job is claimed with ``FOR UPDATE SKIP LOCKED`` so two workers never take the same row. The claim
sets a five-minute lease. The worker abandons work at 4.5 minutes, finishing is guarded by the
worker id, the running status and an unexpired lease (so a late finisher cannot overwrite a job the
sweep already failed), and the sweep fails jobs whose lease ran out with ``lease_expired``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, update

from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import Database, rows_changed, scoped
from app.platform.models import Job

LEASE = timedelta(minutes=5)
ABANDON_AFTER = timedelta(minutes=4, seconds=30)
SLOTS = 5


@dataclass(frozen=True)
class Claimed:
    job_id: str
    workspace_id: str
    case_id: str
    kind: str
    worker_id: str
    started_at: datetime

    def abandon_at(self) -> datetime:
        return self.started_at + ABANDON_AFTER


def enqueue(
    session: Any,
    ctx: WorkspaceContext,
    case_id: str,
    *,
    kind: str = "extraction",
    now: Clock = utc_now,
) -> Job:
    moment = now()
    job = Job(
        job_id=new_id(),
        workspace_id=ctx.workspace_id,
        case_id=case_id,
        kind=kind,
        status="queued",
        created_at=moment,
        updated_at=moment,
        attempts=0,
    )
    session.add(job)
    session.flush()
    return job


def claim_next(db: Database, worker_id: str, *, now: Clock = utc_now) -> Claimed | None:
    """Take the oldest queued job, or None. Safe to call from several workers at once."""
    with db.begin() as session:
        job = session.execute(
            select(Job)
            .where(Job.status == "queued")
            .order_by(Job.created_at, Job.job_id)
            .limit(1)
            .with_for_update(skip_locked=True)
        ).scalar_one_or_none()
        if job is None:
            return None
        moment = now()
        job.status = "running"
        job.worker_id = worker_id
        job.lease_expires_at = moment + LEASE
        job.attempts += 1
        job.updated_at = moment
        return Claimed(job.job_id, job.workspace_id, job.case_id, job.kind, worker_id, moment)


def finish(
    db: Database,
    claimed: Claimed,
    status: str,
    failure_reason: str | None = None,
    *,
    now: Clock = utc_now,
) -> bool:
    """Guarded final write; False when the job is no longer this worker's running, unexpired job."""
    moment = now()
    with db.begin() as session:
        result = session.execute(
            update(Job)
            .where(
                Job.job_id == claimed.job_id,
                Job.status == "running",
                Job.worker_id == claimed.worker_id,
                Job.lease_expires_at > moment,
            )
            .values(
                status=status,
                failure_reason=failure_reason,
                updated_at=moment,
                lease_expires_at=None,
            )
            .execution_options(synchronize_session=False)
        )
        return rows_changed(result) > 0


def sweep_leases(db: Database, *, now: Clock = utc_now) -> int:
    """Fail every running job whose lease has run out."""
    moment = now()
    with db.begin() as session:
        result = session.execute(
            update(Job)
            .where(Job.status == "running", Job.lease_expires_at <= moment)
            .values(
                status="failed",
                failure_reason="lease_expired",
                updated_at=moment,
                lease_expires_at=None,
            )
            .execution_options(synchronize_session=False)
        )
        return rows_changed(result)


def running_count(db: Database) -> int:
    with db.begin() as session:
        return len(session.execute(select(Job.job_id).where(Job.status == "running")).all())


def job_view(job: Job) -> dict[str, Any]:
    return {
        "jobId": job.job_id,
        "status": job.status,
        "progress": {},
        "failureReason": job.failure_reason,
    }


def get_job(db: Database, ctx: WorkspaceContext, job_id: str) -> dict[str, Any]:
    with db.begin() as session:
        return job_view(scoped(session, ctx, Job, "job_id").require(job_id, what="The job"))
