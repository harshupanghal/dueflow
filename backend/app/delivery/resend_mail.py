"""Real mail over Resend's HTTPS API (C8, BR8.5): same interface as SMTP and the file mailbox.

Chosen over SMTP when ``RESEND_API_KEY`` is set. It talks HTTPS on port 443, so it still works on
hosts that block outbound SMTP ports (Render's free plan blocks 25, 465 and 587). ``rejected``
means nothing was delivered (Resend answered with a refusal, or no connection was made);
``unknown`` means the request may have reached Resend and is never retried. When an allowlist is
configured, no other address is ever contacted.
"""

from __future__ import annotations

from collections.abc import Sequence
from email.utils import formataddr
from typing import Any

import httpx

from app.delivery.mail import SYSTEM_TEMPLATES, MailError
from app.delivery.mail_html import render

RESEND_URL = "https://api.resend.com/emails"
RESEND_TIMEOUT_SECONDS = 20.0  # below the send timeout of BR8.5


class ResendMail:
    def __init__(
        self,
        *,
        api_key: str,
        from_address: str,
        allowlist: Sequence[str] = (),
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.from_address = from_address
        self.allowlist = frozenset(a.strip().lower() for a in allowlist if a.strip())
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
    ) -> str:
        if self.allowlist and to.strip().lower() not in self.allowlist:
            raise MailError("rejected")
        payload: dict[str, Any] = {
            "from": formataddr((name, self.from_address)) if name else self.from_address,
            "to": [to],
            "subject": subject,
            "text": text,
        }
        if html:
            payload["html"] = html
        headers = {"Authorization": f"Bearer {self._api_key}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        try:
            with httpx.Client(timeout=RESEND_TIMEOUT_SECONDS, transport=self._transport) as client:
                response = client.post(RESEND_URL, json=payload, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise MailError("rejected") from exc  # the request never left this machine
        except httpx.HTTPError as exc:
            raise MailError("unknown") from exc
        if response.status_code >= 500:
            raise MailError("unknown")
        if response.status_code >= 400:
            raise MailError("rejected")  # e.g. unverified sending domain, bad key, rate limit
        message_id = response.json().get("id")
        if not isinstance(message_id, str) or not message_id:
            raise MailError("unknown")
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
        if attachments:  # file contents are not passed here: refuse rather than send without them
            raise MailError("rejected")
        return self._deliver(to, subject, body, idempotency_key=idempotency_key)

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        subject, body = SYSTEM_TEMPLATES[template]
        return self._deliver(
            to,
            subject,
            body.format(**variables),
            html=render(template, variables["link"]),
            name="DueFlow",
        )
