"""SMTP adapter: what is sent, what is refused and what stays unknown. No network, no database."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

import pytest

from app.delivery.mail import MailError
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


def _mail(
    server: FakeServer, monkeypatch: pytest.MonkeyPatch, allow: tuple[str, ...] = ()
) -> SmtpMail:
    mail = SmtpMail(
        host="smtp.example", port=587, user="me@example.test", password="x", allowlist=allow
    )
    monkeypatch.setattr(mail, "_connect", lambda: server)
    return mail


def _send(mail: SmtpMail, attachments: list[dict[str, str]] | None = None) -> str:
    return mail.send_approved_message(
        to="buyer@example.test",
        subject="S",
        body="B",
        attachments=attachments or [],
        idempotency_key="k",
    )


def test_sends_one_message_to_one_recipient(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    message_id = _send(_mail(server, monkeypatch, ("Buyer@Example.test",)))
    [message] = server.sent
    assert (message["To"], message["From"]) == ("buyer@example.test", "me@example.test")
    assert message["Message-ID"] == message_id
    assert message["Cc"] is None and message["Bcc"] is None


def test_from_address_defaults_to_user_when_not_given(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    message_id = _send(_mail(server, monkeypatch, ("buyer@example.test",)))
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
        allowlist=("buyer@example.test",),
    )
    monkeypatch.setattr(mail, "_connect", lambda: server)
    _send(mail)
    assert server.sent[0]["From"] == "noreply@example.test"


def test_an_address_off_the_allowlist_is_never_contacted(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    with pytest.raises(MailError, match="rejected"):
        _send(_mail(server, monkeypatch, ("someone@else.test",)))
    assert server.sent == []


def test_attachments_are_refused_not_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    server = FakeServer()
    with pytest.raises(MailError, match="rejected"):
        _send(_mail(server, monkeypatch), [{"documentId": "d"}])
    assert server.sent == []


@pytest.mark.parametrize(
    ("failure", "kind"),
    [
        (smtplib.SMTPRecipientsRefused({}), "rejected"),
        (smtplib.SMTPServerDisconnected(), "unknown"),
        (TimeoutError(), "unknown"),
    ],
)
def test_failures_are_classified(
    monkeypatch: pytest.MonkeyPatch, failure: Exception, kind: str
) -> None:
    with pytest.raises(MailError, match=kind):
        _send(_mail(FakeServer(failure), monkeypatch))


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
