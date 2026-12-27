"""Real mail over Resend's HTTPS API (C8, BR8.5): same interface as SMTP and the file mailbox.

Chosen over SMTP when ``RESEND_API_KEY`` is set. It talks HTTPS on port 443, so it still works on
hosts that block outbound SMTP ports (Render's free plan blocks 25, 465 and 587). ``rejected``
means nothing was delivered (Resend answered with a refusal, or no connection was made);
``unknown`` means the request may have reached Resend and is never retried. A refusal keeps
Resend's HTTP status and its error name (for example ``validation_error`` for an unverified
sending domain) for the log; Resend's message text is never kept, since it can name an address.
"""

from __future__ import annotations

import base64
from collections.abc import Sequence
from email.utils import formataddr
from typing import Any

import httpx

from app.delivery.mail import SYSTEM_TEMPLATES, MailError
from app.delivery.mail_html import render

RESEND_URL = "https://api.resend.com/emails"
RESEND_TIMEOUT_SECONDS = 20.0  # below the send timeout of BR8.5


def _error_name(response: httpx.Response) -> str | None:
    try:
        name = response.json().get("name")
    except (ValueError, AttributeError):
        return None
    return name if isinstance(name, str) else None


class ResendMail:
    def __init__(
        self,
        *,
        api_key: str,
        from_address: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.from_address = from_address
        self._transport = transport  # tests pass an httpx.MockTransport; never a network call

    def _deliver(
        self,
        to: str,
        subject: str,
        text: str,
        *,
        html: str | None = None,
        name: str = "",
        idempotency_key: str | None = None,
        attachments: Sequence[dict[str, Any]] = (),
    ) -> str:
        payload: dict[str, Any] = {
            "from": formataddr((name, self.from_address)) if name else self.from_address,
            "to": [to],
            "subject": subject,
            "text": text,
        }
        if html:
            payload["html"] = html
        if attachments:
            payload["attachments"] = [
                {"filename": a["name"], "content": base64.b64encode(a["data"]).decode()}
                for a in attachments
            ]
        headers = {"Authorization": f"Bearer {self._api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        try:
            with httpx.Client(timeout=RESEND_TIMEOUT_SECONDS, transport=self._transport) as client:
                response = client.post(RESEND_URL, json=payload, headers=headers)
        except httpx.ConnectTimeout as exc:
            raise MailError("rejected", "timeout", cause=exc) from exc  # never left this machine
        except httpx.ConnectError as exc:
            raise MailError("rejected", "connect_failed", cause=exc) from exc
        except httpx.TimeoutException as exc:
            raise MailError("unknown", "timeout", cause=exc) from exc
        except httpx.HTTPError as exc:
            raise MailError("unknown", "send_interrupted", cause=exc) from exc
        status = response.status_code
        if status >= 400:
            kind, reason = (
                ("unknown", "provider_error") if status >= 500 else ("rejected", "provider_refused")
            )
            # e.g. 403 validation_error: unverified sending domain; 401 missing_api_key; 429 rate limit
            raise MailError(
                kind, reason, provider_status=status, provider_error=_error_name(response)
            )
        try:
            message_id = response.json().get("id")
        except ValueError:
            message_id = None
        if not isinstance(message_id, str) or not message_id:
            raise MailError("unknown", "bad_response", provider_status=status)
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
        return self._deliver(
            to, subject, body, idempotency_key=idempotency_key, attachments=attachments
        )

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        subject, body = SYSTEM_TEMPLATES[template]
        return self._deliver(
            to,
            subject,
            body.format(**variables),
            html=render(template, variables["link"]),
            name="DueFlow",
        )
