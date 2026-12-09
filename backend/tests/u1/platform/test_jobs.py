"""Step 14: claim with SKIP LOCKED, leases, guarded finish and the worker loop, on the real database."""

from __future__ import annotations

import threading
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app import worker as worker_module
from app.platform import jobs
from app.platform.db import Database
from app.platform.models import Job
from app.settings import Settings
from app.worker import JobFailure, Worker, run_claimed
from tests.u1.apihelp import new_case, signed_in
from tests.u1.factories import NOW, ctx_for, make_buyer, make_case, make_user, make_workspace

pytestmark = pytest.mark.db


class Tick:
    def __init__(self) -> None:
        self.t = NOW

    def __call__(self):
        return self.t


@pytest.fixture()
def seeded(migrated_db: Database):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace cascade"))
        ws = make_workspace(s)
        user = make_user(s, ws)
        case = make_case(s, ws, make_buyer(s, ws), user)
        ctx = ctx_for(ws, user)
        return migrated_db, ctx, case.case_id


def enqueue(db, ctx, case_id, at=NOW, n=1):
    ids = []
    for i in range(n):
        with db.begin() as s:
            ids.append(
                jobs.enqueue(s, ctx, case_id, now=lambda i=i: at + timedelta(seconds=i)).job_id
            )
    return ids


def state(db, job_id) -> Job:
    with db.begin() as s:
        job = s.get(Job, job_id)
        s.expunge(job)
        return job


def test_claim_sets_lease_worker_and_attempt(seeded) -> None:
    db, ctx, case_id = seeded
    (job_id,) = enqueue(db, ctx, case_id)
    claimed = jobs.claim_next(db, "w1", now=lambda: NOW)
    assert (
        claimed
        and claimed.job_id == job_id
        and claimed.abandon_at() == NOW + timedelta(minutes=4, seconds=30)
    )
    job = state(db, job_id)
    assert (job.status, job.worker_id, job.attempts) == ("running", "w1", 1)
    assert job.lease_expires_at == NOW + timedelta(minutes=5)
    assert jobs.claim_next(db, "w1", now=lambda: NOW) is None


def test_oldest_first(seeded) -> None:
    db, ctx, case_id = seeded
    first, second = enqueue(db, ctx, case_id, n=2)
    assert jobs.claim_next(db, "w", now=lambda: NOW).job_id == first
    assert jobs.claim_next(db, "w", now=lambda: NOW).job_id == second


def test_two_workers_never_claim_the_same_job(seeded) -> None:
    db, ctx, case_id = seeded
    enqueue(db, ctx, case_id, n=8)
    barrier = threading.Barrier(4, timeout=10)
    taken: list[str] = []
    lock = threading.Lock()

    def work(name: str) -> None:
        barrier.wait()
        while (c := jobs.claim_next(db, name, now=lambda: NOW)) is not None:
            with lock:
                taken.append(c.job_id)

    threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(4)]
    [t.start() for t in threads]
    [t.join(timeout=30) for t in threads]
    assert len(taken) == 8 and len(set(taken)) == 8


def test_expired_lease_fails_the_job_and_a_late_finisher_cannot_overwrite(seeded) -> None:
    db, ctx, case_id = seeded
    (job_id,) = enqueue(db, ctx, case_id)
    claimed = jobs.claim_next(db, "slow", now=lambda: NOW)
    assert jobs.sweep_leases(db, now=lambda: NOW + timedelta(minutes=4)) == 0
    assert jobs.sweep_leases(db, now=lambda: NOW + timedelta(minutes=5, seconds=1)) == 1
    job = state(db, job_id)
    assert (job.status, job.failure_reason) == ("failed", "lease_expired")
    assert jobs.finish(db, claimed, "succeeded", now=lambda: NOW + timedelta(minutes=6)) is False
    assert state(db, job_id).status == "failed"


def test_finish_after_the_lease_without_a_sweep_is_also_refused(seeded) -> None:
    db, ctx, case_id = seeded
    (job_id,) = enqueue(db, ctx, case_id)
    claimed = jobs.claim_next(db, "w", now=lambda: NOW)
    assert (
        jobs.finish(db, claimed, "succeeded", now=lambda: NOW + timedelta(minutes=5, seconds=1))
        is False
    )
    assert state(db, job_id).status == "running"


def test_another_worker_cannot_finish_my_job(seeded) -> None:
    db, ctx, case_id = seeded
    (job_id,) = enqueue(db, ctx, case_id)
    claimed = jobs.claim_next(db, "mine", now=lambda: NOW)
    impostor = jobs.Claimed(
        claimed.job_id, claimed.workspace_id, claimed.case_id, claimed.kind, "other", NOW
    )
    assert jobs.finish(db, impostor, "succeeded", now=lambda: NOW) is False
    assert jobs.finish(db, claimed, "succeeded", now=lambda: NOW) is True
    assert state(db, job_id).status == "succeeded"


def test_run_claimed_outcomes(seeded) -> None:
    db, ctx, case_id = seeded
    clock = Tick()
    ids = enqueue(db, ctx, case_id, n=4)

    def ok(_c):
        return None

    def fails(_c):
        raise JobFailure("provider_timeout")

    def boom(_c):
        raise RuntimeError("TEXT FROM A DOCUMENT")

    def slow(c):
        clock.t = NOW + timedelta(minutes=4, seconds=31)

    results = []
    for handler in (ok, fails, boom, slow):
        claimed = jobs.claim_next(db, "w", now=lambda: NOW)
        results.append(
            run_claimed(
                db, {"extraction": handler}, claimed, clock if handler is slow else (lambda: NOW)
            )
        )
        clock.t = NOW
    assert results == ["succeeded", "failed", "failed", "failed"]
    reasons = [state(db, i).failure_reason for i in ids]
    assert reasons == [None, "provider_timeout", "internal_error", "abandoned"]
    assert "DOCUMENT" not in str(reasons)


def test_run_claimed_reports_a_lost_lease(seeded) -> None:
    db, ctx, case_id = seeded
    enqueue(db, ctx, case_id)
    claimed = jobs.claim_next(db, "w", now=lambda: NOW)
    late = Tick()

    def handler(_c):
        late.t = NOW + timedelta(minutes=6)

    assert run_claimed(db, {"extraction": handler}, claimed, late) == "lost"


def test_worker_tick_fills_slots_logs_heartbeat_and_drains(seeded) -> None:
    import io

    from app.platform.logging import configure_logging

    stream = io.StringIO()
    configure_logging(stream)
    db, ctx, case_id = seeded
    ids = enqueue(db, ctx, case_id, n=7)
    seen: list[str] = []
    gate = threading.Event()

    def handler(c):
        seen.append(c.claimed.job_id)
        gate.wait(10)

    clock = Tick()
    w = Worker(db, {"extraction": handler}, "wk", slots=5, now=clock)
    assert w.tick() == 5
    assert jobs.running_count(db) == 5
    assert w.tick() == 0  # no free slot, nothing claimed
    gate.set()
    w.drain()
    assert w.tick() == 2
    w.drain()
    assert {state(db, i).status for i in ids} == {"succeeded"}
    assert "worker_heartbeat" in stream.getvalue()


def test_worker_sweeps_and_run_forever_stops(seeded) -> None:
    db, ctx, case_id = seeded
    (job_id,) = enqueue(db, ctx, case_id)
    jobs.claim_next(db, "dead-worker", now=lambda: NOW - timedelta(hours=1))
    stop = threading.Event()
    w = Worker(db, {"extraction": lambda c: None}, "wk", now=lambda: NOW)
    t = threading.Thread(target=w.run_forever, args=(stop, 0.05))
    t.start()
    for _ in range(100):
        if state(db, job_id).status == "failed":
            break
        stop.wait(0.05)
    stop.set()
    t.join(timeout=10)
    assert state(db, job_id).failure_reason == "lease_expired"
    assert not t.is_alive()


def test_job_failure_carries_its_reason() -> None:
    assert JobFailure("x").reason == "x" and worker_module.HEARTBEAT_SECONDS == 30.0


def test_get_job_route_is_scoped(settings: Settings, migrated_db: Database, tmp_path: Path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    case = new_case(client)
    other, _, _ = signed_in(settings, db, tmp_path, "other@globex.example.test", "Other")
    with db.begin() as s:
        user_ctx = ctx_for(
            make_ws := s.get(
                __import__("app.platform.models", fromlist=["Workspace"]).Workspace, ws_id
            ),
            make_user(s, make_ws),
        )
        job_id = jobs.enqueue(s, user_ctx, case["caseId"]).job_id
    r = client.get(f"/v1/jobs/{job_id}")
    assert r.status_code == 200 and r.json() == {
        "jobId": job_id,
        "status": "queued",
        "progress": {},
        "failureReason": None,
    }
    assert other.get(f"/v1/jobs/{job_id}").status_code == 404
    assert client.get("/v1/jobs/nope").status_code == 404
    _ = select
