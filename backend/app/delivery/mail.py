"""Mail provider adapter (C8, BR8.5) and the file-based test mailbox.

The default implementation writes one JSON file per message under ``MAILBOX_ROOT`` (atomically: a
temporary name, then a rename). It is the stand-in for a real provider in development, tests and the
walking skeleton. Message bodies are never logged. Exactly one recipient; no CC or BCC.
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol


class MailError(Exception):
    """``kind`` is ``rejected`` (the provider refused) or ``unknown`` (no answer; never retried)."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


class MailProvider(Protocol):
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
            raise MailError("rejected") from exc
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
                "attachments": len(attachments),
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
