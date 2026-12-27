"""Mail provider adapter (C8, BR8.5) and the file-based test mailbox.

The default implementation writes one JSON file per message under ``MAILBOX_ROOT`` (atomically: a
temporary name, then a rename). It is the stand-in for a real provider in development, tests and the
walking skeleton. Message bodies are never logged. Exactly one recipient; no CC or BCC.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Protocol


class MailError(Exception):
    """``kind`` is ``rejected`` (nothing was delivered) or ``unknown`` (no answer; never retried).

    The rest says why, for the log only: ``reason`` is a short fixed word (``connect_failed``,
    ``timeout``, ``tls_failed``, ``auth_failed``, ``recipient_refused``, ``sender_refused``,
    ``data_refused``, ``send_interrupted``, ``provider_refused``, ``provider_error``,
    ``bad_response``, ``write_failed``); ``smtp_code`` and
    ``provider_status`` are the server's numeric answer; ``provider_error`` is the provider's own
    error name; ``exception_type`` names the underlying exception. None of them can hold an
    address or message text: SMTP and provider message strings are never kept.
    """

    def __init__(
        self,
        kind: str,
        reason: str = "",
        *,
        smtp_code: int | None = None,
        provider_status: int | None = None,
        provider_error: str | None = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(kind)
        self.kind = kind
        self.reason = reason or kind
        self.smtp_code = smtp_code
        self.provider_status = provider_status
        self.provider_error = provider_error
        self.exception_type = type(cause).__name__ if cause is not None else None


_SAFE_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,59}$")


def failure_fields(exc: MailError) -> dict[str, Any]:
    """The log fields of a mail failure: the one owner of how every caller logs one."""
    fields: dict[str, Any] = {"error_kind": exc.kind, "mail_reason": exc.reason}
    if exc.smtp_code is not None:
        fields["smtp_code"] = exc.smtp_code
    if exc.provider_status is not None:
        fields["provider_status"] = exc.provider_status
    if exc.provider_error and _SAFE_NAME.match(exc.provider_error):
        fields["provider_error"] = (
            exc.provider_error
        )  # an error name like validation_error, never free text
    if exc.exception_type:
        fields["exception_type"] = exc.exception_type
    return fields


# How a caller hands over system mail: a mail server can take a minute to answer or to fail, so a
# route passes ``BackgroundTasks.add_task`` and the person gets their answer first.
Later = Callable[..., None]


def run_now(task: Callable[..., None], *args: Any, **kwargs: Any) -> None:
    task(*args, **kwargs)


class MailProvider(Protocol):
    """An attachment is a file's ``name``, ``mimeType`` and ``data`` (its bytes)."""

    def send_approved_message(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        attachments: Sequence[dict[str, Any]],
        idempotency_key: str,
    ) -> str: ...

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str: ...


SYSTEM_TEMPLATES = {
    "verify": (
        "Verify your DueFlow email address",
        "Open this link to verify your address: {link}",
    ),
    "reset": (
        "Reset your DueFlow password",
        "Open this link within an hour to choose a new password: {link}",
    ),
    "account-exists": (
        "You already have a DueFlow account",
        "Someone, probably you, asked for a new workspace with this address. You already have an "
        'account: sign in, then choose "Create another workspace" in the menu beside your '
        "workspace's name: {link}",
    ),
    "invite": (
        "You are invited to DueFlow",
        "Open this link to join the workspace: {link}",
    ),
}


class FileMailbox:
    """Writes each message as ``<root>/<time>-<id>.json``; used by tests and the verification command."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _write(self, payload: dict[str, Any]) -> str:
        message_id = str(uuid.uuid4())
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            final = self.root / f"{message_id}.json"
            temporary = self.root / f".{message_id}.tmp"
            temporary.write_text(
                json.dumps({**payload, "providerMessageId": message_id}), encoding="utf-8"
            )
            os.replace(temporary, final)
        except OSError as exc:
            raise MailError("rejected", "write_failed", cause=exc) from exc
        return message_id

    def send_approved_message(
        self,
        *,
        to: str,
        subject: str,
        body: str,
        attachments: Sequence[dict[str, Any]],
        idempotency_key: str,
    ) -> str:
        return self._write(
            {
                "kind": "approved",
                "to": to,
                "subject": subject,
                "body": body,
                "attachments": [a["name"] for a in attachments],
                "idempotencyKey": idempotency_key,
            }
        )

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        subject, body = SYSTEM_TEMPLATES[template]
        return self._write(
            {
                "kind": "system",
                "template": template,
                "to": to,
                "subject": subject,
                "body": body.format(**variables),
            }
        )


def read_mailbox(root: Path) -> list[dict[str, Any]]:
    """All messages in the mailbox, oldest first (for tests and the verification command)."""
    if not root.exists():
        return []
    files = sorted((p for p in root.glob("*.json")), key=lambda p: (p.stat().st_mtime_ns, p.name))
    return [json.loads(p.read_text(encoding="utf-8")) for p in files]
