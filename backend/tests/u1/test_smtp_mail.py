"""SMTP adapter: what is sent, what is refused and what stays unknown. No network, no database."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

import pytest

from app.delivery.mail import MailError, failure_fields
from app.delivery.smtp_mail import SmtpMail


class FakeServer:
    def __init__(self, fail: Exception | None = None) -> None:
        self.fail = fail
        self.sent: list[EmailMessage] = []

    def send_message(self, message: EmailMessage) -> None:
        if self.fail:
            raise self.fail
        self.sent.append(message)

    def close(self) -> None:
        pass


def _mail(server: FakeServer, monkeypatch: pytest.MonkeyPatch) -> SmtpMail:
    mail = SmtpMail(host="smtp.example", port=587, user="me@example.test", password="x")
    monkeypatch.setattr(mail, "_connect", lambda: server)
    return mail


def _send(mail: SmtpMail, attachments: list[dict[str, Any]] | None = None) -> str:
    return mail.send_approved_message(
        to="buyer@example.test",
        subject="S",
        body="B",
        attachments=attachments or [],
        idempotency_key="k",
    )


def test_sends_one_message_to_one_recipient(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    message_id = _send(_mail(server, monkeypatch))
    [message] = server.sent
    assert (message["To"], message["From"]) == ("buyer@example.test", "me@example.test")
    assert message["Message-ID"] == message_id
    assert message["Cc"] is None and message["Bcc"] is None


def test_from_address_defaults_to_user_when_not_given(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    message_id = _send(_mail(server, monkeypatch))
    [message] = server.sent
    assert message["From"] == "me@example.test"
    assert message_id == message["Message-ID"]


def test_from_address_can_differ_from_the_login_user(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resend-style setup: the SMTP login is a fixed username, not an email address."""
    server = FakeServer()
    mail = SmtpMail(
        host="smtp.resend.com",
        port=587,
        user="resend",
        password="re_x",  # pragma: allowlist secret
        from_address="noreply@example.test",
    )
    monkeypatch.setattr(mail, "_connect", lambda: server)
    _send(mail)
    assert server.sent[0]["From"] == "noreply@example.test"


def test_any_address_is_sent_to(monkeypatch: pytest.MonkeyPatch) -> None:
    """There is no recipient allow-list: every address is sent to (decision 2026-12-24)."""
    server = FakeServer()
    for to in ("someone@bravealias.com", "buyer@another.example"):
        _mail(server, monkeypatch).send_system_mail(
            to=to, template="verify", variables={"link": "http://x"}
        )
    assert [m["To"] for m in server.sent] == ["someone@bravealias.com", "buyer@another.example"]


def test_attachments_travel_as_files_with_their_names(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    files = [
        {"name": "Invoice \u0967.pdf", "mimeType": "application/pdf", "data": b"%PDF-1"},
        {"name": "lines.csv", "mimeType": "text/csv", "data": b"a,b\n"},
    ]
    _send(_mail(server, monkeypatch), files)
    [message] = server.sent
    parts = list(message.iter_attachments())
    assert [(p.get_filename(), p.get_content_type()) for p in parts] == [
        ("Invoice \u0967.pdf", "application/pdf"),
        ("lines.csv", "text/csv"),
    ]
    assert [p.get_payload(decode=True) for p in parts] == [b"%PDF-1", b"a,b\n"]
    body = message.get_body()
    assert body is not None and body.get_content().strip() == "B"


@pytest.mark.parametrize(
    ("failure", "kind", "reason", "code"),
    [
        (
            smtplib.SMTPRecipientsRefused({"b@x.test": (550, b"no such user b@x.test")}),
            "rejected",
            "recipient_refused",
            550,
        ),
        (smtplib.SMTPRecipientsRefused({}), "rejected", "recipient_refused", None),
        (
            smtplib.SMTPSenderRefused(553, b"not allowed", "me@x.test"),
            "rejected",
            "sender_refused",
            553,
        ),
        (smtplib.SMTPDataError(554, b"spam"), "rejected", "data_refused", 554),
        (smtplib.SMTPServerDisconnected(), "unknown", "send_interrupted", None),
        (TimeoutError(), "unknown", "send_interrupted", None),
    ],
)
def test_send_failures_say_why(
    monkeypatch: pytest.MonkeyPatch, failure: Exception, kind: str, reason: str, code: int | None
) -> None:
    with pytest.raises(MailError) as caught:
        _send(_mail(FakeServer(failure), monkeypatch))
    assert (caught.value.kind, caught.value.reason, caught.value.smtp_code) == (kind, reason, code)
    fields = failure_fields(caught.value)
    assert "b@x.test" not in str(fields) and "spam" not in str(fields)  # no address, no server text


class FakeSmtp:
    """Stands in for smtplib.SMTP: each step can fail the way a real server does."""

    def __init__(self, fail_at: str, error: Exception, auth: str = "LOGIN PLAIN XOAUTH2") -> None:
        self.fail_at, self.error, self.closed = fail_at, error, False
        self.esmtp_features = {"auth": f" {auth}"}
        self.signed_in_with: str | None = None

    def ehlo_or_helo_if_needed(self) -> None:
        pass

    def starttls(self, context: object) -> None:
        if self.fail_at == "starttls":
            raise self.error

    def auth_plain(self) -> str:
        return "plain"

    def auth(self, mechanism: str, authobject: object) -> tuple[int, bytes]:
        self.signed_in_with = mechanism
        if self.fail_at == "login":
            raise self.error
        return 235, b"ok"

    def login(self, user: str, password: str) -> None:
        self.signed_in_with = "login()"
        if self.fail_at == "login":
            raise self.error

    def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    ("fail_at", "error", "reason", "code"),
    [
        ("starttls", smtplib.SMTPNotSupportedError("no STARTTLS"), "tls_failed", None),
        ("starttls", smtplib.SMTPResponseException(454, b"TLS not available"), "tls_failed", 454),
        (
            "login",
            smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted"),
            "auth_failed",
            535,
        ),
        ("login", smtplib.SMTPServerDisconnected(), "auth_failed", None),
    ],
)
def test_connection_steps_say_which_one_failed(
    monkeypatch: pytest.MonkeyPatch, fail_at: str, error: Exception, reason: str, code: int | None
) -> None:
    fake = FakeSmtp(fail_at, error)
    monkeypatch.setattr(smtplib, "SMTP", lambda *a, **k: fake)
    mail = SmtpMail(host="smtp.example", port=587, user="u", password="p")
    with pytest.raises(MailError) as caught:
        _send(mail)
    assert (caught.value.kind, caught.value.reason, caught.value.smtp_code) == (
        "rejected",
        reason,
        code,
    )
    assert fake.closed


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (TimeoutError(), "timeout"),
        (ConnectionRefusedError(), "connect_failed"),
        (OSError("Network is unreachable"), "connect_failed"),
        (ssl.SSLError("bad handshake"), "tls_failed"),
    ],
)
def test_connecting_failures_say_why(
    monkeypatch: pytest.MonkeyPatch, error: Exception, reason: str
) -> None:
    def refuse(*_a: object, **_k: object) -> None:
        raise error

    monkeypatch.setattr(smtplib, "SMTP", refuse)
    monkeypatch.setattr(smtplib, "SMTP_SSL", refuse)
    for port in (587, 465):
        mail = SmtpMail(host="smtp.example", port=port, user="u", password="p")
        with pytest.raises(MailError) as caught:
            _send(mail)
        assert (caught.value.kind, caught.value.reason) == ("rejected", reason)
        assert caught.value.exception_type == type(error).__name__


@pytest.mark.parametrize("template", ["verify", "reset", "invite"])
def test_system_mail_has_plain_and_styled_parts(
    monkeypatch: pytest.MonkeyPatch, template: str
) -> None:
    server = FakeServer()
    _mail(server, monkeypatch).send_system_mail(
        to="a@example.test", template=template, variables={"link": 'http://x/y?t="<z>&a=1'}
    )
    [message] = server.sent
    plain, html = message.iter_parts()
    assert 'http://x/y?t="<z>&a=1' in plain.get_content()
    assert 'href="http://x/y?t=&quot;&lt;z&gt;&amp;a=1"' in html.get_content()
    assert message["From"] == "DueFlow <me@example.test>"
