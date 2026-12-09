"""Test doubles for the mail provider: one that refuses and one that never answers (NFR10.6)."""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any

from app.delivery.mail import MailError


class FailingMail:
    """Raises a typed error: ``rejected`` (provider refused) or ``unknown`` (no answer)."""

    def __init__(self, kind: str = "rejected") -> None:
        self.kind = kind
        self.calls = 0

    def send_approved_message(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        attachments: Sequence[dict[str, Any]],
        idempotency_key: str,
    ) -> str:
        self.calls += 1
        raise MailError(self.kind)

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        self.calls += 1
        raise MailError(self.kind)


class HangingMail:
    """Blocks for ``seconds`` before answering, to exercise the 30-second timeout with a short one."""

    def __init__(self, seconds: float = 2.0) -> None:
        self.seconds = seconds
        self.calls = 0

    def send_approved_message(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        attachments: Sequence[dict[str, Any]],
        idempotency_key: str,
    ) -> str:
        self.calls += 1
        time.sleep(self.seconds)
        return "late-message-id"

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        self.calls += 1
        time.sleep(self.seconds)
        return "late-message-id"
