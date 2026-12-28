"""Background worker: claims jobs and runs them in up to five slots (NFR5.6, NFR12.4).

``python -m app.worker`` runs it beside the API. Handlers are registered by kind and raise
``JobFailure(reason)`` for an expected failure; anything else is recorded as ``internal_error`` (the
exception text is never stored or logged, because it might contain document text).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime

from app.platform import jobs
from app.platform.context import Clock, utc_now
from app.platform.db import Database
from app.platform.job_types import Handler, JobContext, JobFailure
from app.platform.logging import configure_logging, log_error, log_event

HEARTBEAT_SECONDS = 30.0
MAINTENANCE_SECONDS = 60.0


def run_claimed(
    db: Database, handlers: dict[str, Handler], claimed: jobs.Claimed, now: Clock = utc_now
) -> str:
    """Run one claimed job and write its outcome; returns the status written (or ``lost``)."""
    context = JobContext(claimed, now)
    status, reason = "succeeded", None
    try:
        handlers[claimed.kind](context)
        if context.expired():
            status, reason = "failed", "abandoned"
    except JobFailure as exc:
        status, reason = "failed", exc.reason
    except Exception:  # noqa: BLE001 - recorded without its message (it may hold document text)
        log_error("job_failed", job_id=claimed.job_id, error_kind="internal_error")
        status, reason = "failed", "internal_error"
    if not jobs.finish(db, claimed, status, reason, now=now):
        log_error("job_finish_lost", job_id=claimed.job_id, error_kind="lease_lost")
        return "lost"
    return status


class Worker:
    def __init__(
        self,
        db: Database,
        handlers: dict[str, Handler],
        worker_id: str,
        *,
        slots: int = jobs.SLOTS,
        now: Clock = utc_now,
        maintenance: Callable[[], None] | None = None,
    ) -> None:
        self.maintenance = maintenance
        self._last_maintenance: datetime | None = None
        self.db, self.handlers, self.worker_id, self.slots, self.now = (
            db,
            handlers,
            worker_id,
            slots,
            now,
        )
        self._pool = ThreadPoolExecutor(max_workers=slots)
        self._futures: set[Future[str]] = set()
        self._last_beat: datetime | None = None

    def tick(self) -> int:
        """One scheduling pass: sweep expired leases, heartbeat, and fill free slots. Returns claims made."""
        self._futures = {f for f in self._futures if not f.done()}
        swept = jobs.sweep_leases(self.db, now=self.now)
        if swept:
            log_event("worker_swept", worker_id=self.worker_id, count=swept)
        moment = self.now()
        if (
            self._last_beat is None
            or (moment - self._last_beat).total_seconds() >= HEARTBEAT_SECONDS
        ):
            log_event("worker_heartbeat", worker_id=self.worker_id, running_jobs=len(self._futures))
            self._last_beat = moment
        if self.maintenance and (
            self._last_maintenance is None
            or (moment - self._last_maintenance).total_seconds() >= MAINTENANCE_SECONDS
        ):
            self._last_maintenance = moment
            try:
                self.maintenance()
            except Exception:  # noqa: BLE001 - retried on the next run; jobs keep being served
                log_error("maintenance_failed", error_kind="internal_error")
        claimed_count = 0
        while len(self._futures) < self.slots:
            claimed = jobs.claim_next(self.db, self.worker_id, now=self.now)
            if claimed is None:
                break
            self._futures.add(
                self._pool.submit(run_claimed, self.db, self.handlers, claimed, self.now)
            )
            claimed_count += 1
        return claimed_count

    def drain(self, timeout: float = 30.0) -> None:
        """Wait for the jobs in flight (tests and shutdown)."""
        for future in list(self._futures):
            future.result(timeout=timeout)
        self._futures = set()

    def run_forever(self, stop: threading.Event, poll_seconds: float = 1.0) -> None:
        while not stop.is_set():
            self.tick()
            stop.wait(poll_seconds)
        self._pool.shutdown(wait=True)


def main() -> None:  # pragma: no cover - process entry point, exercised by the verification command
    import signal
    import uuid

    from app.documents.open_store import open_store
    from app.extraction.handler import build_handlers
    from app.lifecycle.maintenance import DailySweep, run_maintenance
    from app.platform.db import create_database
    from app.settings import load_settings
    from app.sources import daily

    configure_logging()
    settings = load_settings()
    db = create_database(settings)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    store = open_store(settings)

    sweep = DailySweep(db, store)

    def maintenance() -> None:  # a problem in one part must not keep the next one waiting
        try:
            run_maintenance(db, store)
        finally:
            try:
                daily.read_next(db)
            finally:
                if settings.document_bucket:  # a folder may be shared by several local databases
                    sweep.run()

    Worker(
        db,
        build_handlers(settings, db),
        f"worker-{uuid.uuid4().hex[:8]}",
        maintenance=maintenance,
    ).run_forever(stop)


if __name__ == "__main__":
    # Run the imported module's ``main``: handlers raise ``app.worker.JobFailure``, which this
    # ``__main__`` copy of the module would not recognise (every failure became internal_error).
    from app.worker import main as run

    run()
