"""Real mail over SMTP (C8, BR8.5): same interface as the file mailbox, chosen when SMTP_HOST is set.

``rejected`` means nothing was delivered; ``unknown`` means the message may have gone and is never
retried. Every failure says which step failed (connecting, TLS, signing in, or the server refusing
the sender, a recipient or the message) and the SMTP reply code, so the log tells them apart.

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


def _code(exc: BaseException) -> int | None:
    code = getattr(exc, "smtp_code", None)
    return code if isinstance(code, int) else None


class SmtpMail:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        user: str,
        password: str,
        from_address: str | None = None,
    ) -> None:
        self.host, self.port, self.user, self._password = host, port, user, password
        self.from_address = from_address or user

    def _connect(self) -> smtplib.SMTP:
        context = ssl.create_default_context()
        try:
            if self.port == 465:
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    self.host, self.port, timeout=SMTP_TIMEOUT_SECONDS, context=context
                )
            else:
                server = smtplib.SMTP(self.host, self.port, timeout=SMTP_TIMEOUT_SECONDS)
        except TimeoutError as exc:
            raise MailError("rejected", "timeout", cause=exc) from exc
        except ssl.SSLError as exc:
            raise MailError("rejected", "tls_failed", cause=exc) from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise MailError("rejected", "connect_failed", cause=exc) from exc
        try:
            if self.port != 465:
                server.starttls(context=context)  # never sign in over an unencrypted connection
        except (OSError, smtplib.SMTPException) as exc:
            server.close()
            raise MailError("rejected", "tls_failed", smtp_code=_code(exc), cause=exc) from exc
        try:
            self._sign_in(server)
        except smtplib.SMTPAuthenticationError as exc:
            server.close()
            raise MailError("rejected", "auth_failed", smtp_code=exc.smtp_code, cause=exc) from exc
        except (OSError, smtplib.SMTPException) as exc:
            server.close()
            raise MailError("rejected", "auth_failed", smtp_code=_code(exc), cause=exc) from exc
        return server

    def _sign_in(self, server: smtplib.SMTP) -> None:
        """One mechanism, so the server's own refusal (Gmail's 535) is what we report.

        ``smtplib.login`` tries every advertised mechanism in turn; after a 535 on the first,
        Gmail closes the connection on the next, and only that disconnect would reach the log.
        """
        server.ehlo_or_helo_if_needed()
        offered = str(server.esmtp_features.get("auth", "")).upper().split()
        if "PLAIN" not in offered:
            server.login(self.user, self._password)
            return
        server.user, server.password = self.user, self._password
        server.auth("PLAIN", server.auth_plain)

    def _deliver(
        self,
        to: str,
        subject: str,
        body: str,
        *,
        html: str | None = None,
        name: str = "",
        attachments: Sequence[dict[str, Any]] = (),
    ) -> str:
        message = EmailMessage()
        sender = formataddr((name, self.from_address)) if name else self.from_address
        message["From"], message["To"], message["Subject"] = sender, to, subject
        message["Message-ID"] = make_msgid()
        message.set_content(body)
        if html:
            message.add_alternative(html, subtype="html")
        for file in attachments:
            maintype, _, subtype = file["mimeType"].partition("/")
            message.add_attachment(
                file["data"], maintype=maintype, subtype=subtype, filename=file["name"]
            )
        server = self._connect()
        try:
            server.send_message(message)
        except smtplib.SMTPRecipientsRefused as exc:
            codes = [code for code, _ in exc.recipients.values()]
            raise MailError(
                "rejected", "recipient_refused", smtp_code=codes[0] if codes else None, cause=exc
            ) from exc
        except smtplib.SMTPSenderRefused as exc:
            raise MailError(
                "rejected", "sender_refused", smtp_code=exc.smtp_code, cause=exc
            ) from exc
        except smtplib.SMTPDataError as exc:
            raise MailError("rejected", "data_refused", smtp_code=exc.smtp_code, cause=exc) from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise MailError("unknown", "send_interrupted", smtp_code=_code(exc), cause=exc) from exc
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
        return self._deliver(to, subject, body, attachments=attachments)

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        subject, body = SYSTEM_TEMPLATES[template]
        return self._deliver(
            to,
            subject,
            body.format(**variables),
            html=render(template, variables["link"]),
            name="DueFlow",
        )
