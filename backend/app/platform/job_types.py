"""What a job handler is given and how it reports an expected failure."""

from __future__ import annotations

from collections.abc import Callable

from app.platform import jobs
from app.platform.context import Clock


class JobFailure(Exception):
    """An expected failure; ``reason`` is a short code shown to the user."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class JobContext:
    def __init__(self, claimed: jobs.Claimed, now: Clock) -> None:
        self.claimed = claimed
        self._now = now

    def expired(self) -> bool:
        return self._now() >= self.claimed.abandon_at()


Handler = Callable[[JobContext], None]
