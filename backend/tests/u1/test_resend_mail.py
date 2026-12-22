"""Resend adapter: what is sent, what is refused and what stays unknown. No network, no database."""

from __future__ import annotations

import json

import httpx
import pytest

from app.delivery.mail import MailError
from app.delivery.resend_mail import RESEND_URL, ResendMail


def _mail(handler, allow: tuple[str, ...] = ()) -> ResendMail:
    return ResendMail(
        api_key="re_test",  # pragma: allowlist secret
        from_address="mail@dueflow.example.test",
        allowlist=allow,
        transport=httpx.MockTransport(handler),
    )


def _system(mail: ResendMail) -> str:
    return mail.send_system_mail(
        to="Owner@Example.test", template="verify", variables={"link": "https://x/verify?token=t"}
    )


def test_sends_system_mail_with_text_and_html() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "msg-1"})

    assert _system(_mail(handler)) == "msg-1"
    [request] = seen
    body = json.loads(request.content)
    assert str(request.url) == RESEND_URL
    assert request.headers["Authorization"] == "Bearer re_test"
    assert body["to"] == ["Owner@Example.test"]
    assert body["from"] == "DueFlow <mail@dueflow.example.test>"
    assert "https://x/verify?token=t" in body["text"] and "<table" in body["html"]


def test_approved_message_is_plain_text_and_carries_the_idempotency_key() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "msg-2"})

    mail = _mail(handler, ("buyer@example.test",))
    mail.send_approved_message(
        to="buyer@example.test", subject="S", body="B", attachments=[], idempotency_key="k-1"
    )
    body = json.loads(seen[0].content)
    assert "html" not in body and body["from"] == "mail@dueflow.example.test"
    assert seen[0].headers["Idempotency-Key"] == "k-1"


def test_allowlist_refuses_other_addresses_without_calling_resend() -> None:
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("Resend was contacted")

    with pytest.raises(MailError) as caught:
        _system(_mail(handler, ("someone@else.test",)))
    assert caught.value.kind == "rejected"


def test_attachments_are_refused() -> None:
    mail = _mail(lambda r: httpx.Response(200, json={"id": "x"}))
    with pytest.raises(MailError) as caught:
        mail.send_approved_message(
            to="a@b.test", subject="S", body="B", attachments=[{"x": "y"}], idempotency_key="k"
        )
    assert caught.value.kind == "rejected"


@pytest.mark.parametrize(
    ("response", "kind"),
    [
        (httpx.Response(403, json={"message": "domain not verified"}), "rejected"),
        (httpx.Response(429, json={}), "rejected"),
        (httpx.Response(502, text="bad gateway"), "unknown"),
        (httpx.Response(200, json={}), "unknown"),
    ],
)
def test_refusals_and_unclear_answers(response: httpx.Response, kind: str) -> None:
    with pytest.raises(MailError) as caught:
        _system(_mail(lambda r: response))
    assert caught.value.kind == kind


@pytest.mark.parametrize(
    ("error", "kind"),
    [(httpx.ConnectError("no route"), "rejected"), (httpx.ReadTimeout("slow"), "unknown")],
)
def test_network_failures(error: Exception, kind: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    with pytest.raises(MailError) as caught:
        _system(_mail(handler))
    assert caught.value.kind == kind
