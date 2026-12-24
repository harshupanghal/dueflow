"""What the log says when mail fails: why, on which attempt, and never the address (no database)."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from typing import Any

import pytest

from app.delivery.mail import MailError, failure_fields
from app.identity.service import send_verification_mail
from app.platform.logging import configure_logging


class AuthFailing:
    calls = 0

    def send_system_mail(self, **_kw: Any) -> str:
        self.calls += 1
        raise MailError("rejected", "auth_failed", smtp_code=535, cause=OSError())


@pytest.fixture()
def log() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(stream)
    yield stream
    configure_logging()


def lines(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]


def test_each_attempt_and_the_final_failure_say_why(log: io.StringIO) -> None:
    send_verification_mail(
        AuthFailing(), "person@private.example", "http://x", sleep=lambda _s: None
    )  # type: ignore[arg-type]
    events = lines(log)
    assert [(e["event"], e.get("attempt"), e.get("attempts")) for e in events] == [
        ("verification_mail_attempt_failed", 1, None),
        ("verification_mail_attempt_failed", 2, None),
        ("verification_mail_failed", None, 3),
    ]
    final = events[-1]
    assert (final["error_kind"], final["mail_reason"], final["smtp_code"]) == (
        "rejected",
        "auth_failed",
        535,
    )
    assert final["exception_type"] == "OSError" and final["level"] == "error"
    assert "person@private.example" not in log.getvalue()


def test_a_success_says_which_attempt(log: io.StringIO) -> None:
    class Ok:
        def send_system_mail(self, **_kw: Any) -> str:
            return "id"

    send_verification_mail(Ok(), "a@b.test", "http://x")  # type: ignore[arg-type]
    assert lines(log) == [
        {
            "event": "verification_mail_sent",
            "attempt": 1,
            "level": "info",
            "ts": lines(log)[0]["ts"],
        }
    ]


def test_failure_fields_leave_out_what_is_unknown() -> None:
    assert failure_fields(MailError("unknown")) == {
        "error_kind": "unknown",
        "mail_reason": "unknown",
    }
