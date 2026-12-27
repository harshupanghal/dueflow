"""Resend adapter: what is sent, what is refused and what stays unknown. No network, no database."""

from __future__ import annotations

import base64
import json

import httpx
import pytest

from app.delivery.mail import MailError, failure_fields
from app.delivery.resend_mail import RESEND_URL, ResendMail


def _mail(handler) -> ResendMail:
    return ResendMail(
        api_key="re_test",  # pragma: allowlist secret
        from_address="mail@dueflow.example.test",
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

    mail = _mail(handler)
    mail.send_approved_message(
        to="buyer@example.test", subject="S", body="B", attachments=[], idempotency_key="k-1"
    )
    body = json.loads(seen[0].content)
    assert "html" not in body and body["from"] == "mail@dueflow.example.test"
    assert seen[0].headers["Idempotency-Key"] == "k-1"


def test_attachments_travel_with_their_names_and_content() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"id": "x"})

    file = {"name": "invoice.pdf", "mimeType": "application/pdf", "data": b"%PDF-1"}
    _mail(handler).send_approved_message(
        to="a@b.test", subject="S", body="B", attachments=[file], idempotency_key="k"
    )
    [sent] = json.loads(seen[0].content)["attachments"]
    assert sent["filename"] == "invoice.pdf" and base64.b64decode(sent["content"]) == b"%PDF-1"


@pytest.mark.parametrize(
    ("response", "kind", "reason", "error_name"),
    [
        (
            httpx.Response(
                403, json={"name": "validation_error", "message": "x@y.test domain not verified"}
            ),
            "rejected",
            "provider_refused",
            "validation_error",
        ),
        (
            httpx.Response(401, json={"name": "missing_api_key"}),
            "rejected",
            "provider_refused",
            "missing_api_key",
        ),
        (httpx.Response(429, json={}), "rejected", "provider_refused", None),
        (httpx.Response(422, text="not json"), "rejected", "provider_refused", None),
        (httpx.Response(502, text="bad gateway"), "unknown", "provider_error", None),
        (httpx.Response(200, json={}), "unknown", "bad_response", None),
        (httpx.Response(200, text="not json"), "unknown", "bad_response", None),
    ],
)
def test_refusals_and_unclear_answers_say_why(
    response: httpx.Response, kind: str, reason: str, error_name: str | None
) -> None:
    with pytest.raises(MailError) as caught:
        _system(_mail(lambda r: response))
    exc = caught.value
    assert (exc.kind, exc.reason, exc.provider_status, exc.provider_error) == (
        kind,
        reason,
        response.status_code,
        error_name,
    )
    assert "x@y.test" not in str(failure_fields(exc))  # Resend's message text is never kept


def test_an_unsafe_provider_error_name_is_not_logged() -> None:
    response = httpx.Response(403, json={"name": "Contact me at x@y.test"})
    with pytest.raises(MailError) as caught:
        _system(_mail(lambda r: response))
    assert "provider_error" not in failure_fields(caught.value)


@pytest.mark.parametrize(
    ("error", "kind", "reason"),
    [
        (httpx.ConnectError("no route"), "rejected", "connect_failed"),
        (httpx.ConnectTimeout("slow dns"), "rejected", "timeout"),
        (httpx.ReadTimeout("slow"), "unknown", "timeout"),
        (httpx.RemoteProtocolError("closed"), "unknown", "send_interrupted"),
    ],
)
def test_network_failures(error: Exception, kind: str, reason: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise error

    with pytest.raises(MailError) as caught:
        _system(_mail(handler))
    assert (caught.value.kind, caught.value.reason) == (kind, reason)
    assert caught.value.exception_type == type(error).__name__
