"""Real mail over SMTP (C8, BR8.5): same interface as the file mailbox, chosen when SMTP_HOST is set.

``rejected`` means nothing was delivered; ``unknown`` means the message may have gone and is never
retried. When an allowlist is configured, no other address is ever contacted.

The SMTP login (``user``) and the address mail appears to come from (``from_address``) are not
always the same account: a provider such as Resend authenticates with a fixed username
("resend") and a verified sending domain, unlike Gmail where they coincide. ``from_address``
defaults to ``user`` so an existing Gmail setup needs no change.
"""

from __future__ import annotations

import smtplib
import ssl
from collections.abc import Sequence
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Any

from app.delivery.mail import SYSTEM_TEMPLATES, MailError
from app.delivery.mail_html import render

SMTP_TIMEOUT_SECONDS = 20.0  # below the send timeout of BR8.5


class SmtpMail:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        user: str,
        password: str,
        from_address: str | None = None,
        allowlist: Sequence[str] = (),
    ) -> None:
        self.host, self.port, self.user, self._password = host, port, user, password
        self.from_address = from_address or user
        self.allowlist = frozenset(a.strip().lower() for a in allowlist if a.strip())

    def _connect(self) -> smtplib.SMTP:
        context = ssl.create_default_context()
        if self.port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(
                self.host, self.port, timeout=SMTP_TIMEOUT_SECONDS, context=context
            )
        else:
            server = smtplib.SMTP(self.host, self.port, timeout=SMTP_TIMEOUT_SECONDS)
            server.starttls(context=context)  # never sign in over an unencrypted connection
        server.login(self.user, self._password)
        return server

    def _deliver(
        self, to: str, subject: str, body: str, *, html: str | None = None, name: str = ""
    ) -> str:
        if self.allowlist and to.strip().lower() not in self.allowlist:
            raise MailError("rejected")
        message = EmailMessage()
        sender = formataddr((name, self.from_address)) if name else self.from_address
        message["From"], message["To"], message["Subject"] = sender, to, subject
        message["Message-ID"] = make_msgid()
        message.set_content(body)
        if html:
            message.add_alternative(html, subtype="html")
        try:
            server = self._connect()
        except (OSError, smtplib.SMTPException) as exc:
            raise MailError("rejected") from exc
        try:
            server.send_message(message)
        except (
            smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused,
            smtplib.SMTPDataError,
        ) as exc:
            raise MailError("rejected") from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise MailError("unknown") from exc
        finally:
            server.close()
        return str(message["Message-ID"])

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
        return self._deliver(to, subject, body)

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        subject, body = SYSTEM_TEMPLATES[template]
        return self._deliver(
            to,
            subject,
            body.format(**variables),
            html=render(template, variables["link"]),
            name="DueFlow",
        )
