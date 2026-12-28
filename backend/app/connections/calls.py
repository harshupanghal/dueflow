"""One request to a provider DueFlow knows by name. The address is always written in our code.

Answers are read up to a size, never followed to another address, and figures are kept as exact
decimals. What a provider writes in an error is not repeated: it is outside text.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import httpx

from app.platform.errors import AppError
from app.platform.logging import log_error

SECONDS = 20.0
MAX_BYTES = 10 * 1024 * 1024
transport: httpx.BaseTransport | None = None  # tests set a MockTransport; never a network call


class ProviderError(AppError):
    """The provider did not do what was asked. ``status_code`` is None when it was not reached."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__("conflict", message, {"reason": "connection_failed"})
        self.status_code = status_code


def _read(response: httpx.Response, name: str) -> bytes:
    body = bytearray()
    for chunk in response.iter_bytes():
        body += chunk
        if len(body) > MAX_BYTES:
            raise ProviderError(f"{name} sent more than 10 MB at once.")
    return bytes(body)


def refusal(name: str, status: int) -> str:
    if status in (401, 403):
        return f"{name} did not accept the connection. An Owner can connect it again in Settings."
    if status == 429:
        return f"{name} takes no more requests for now. Try again later."
    if status == 404:
        return f"{name} does not have that record any more."
    return f"{name} answered with an error ({status}). Try again later."


def send(name: str, method: str, url: str, **request: Any) -> tuple[int, bytes]:
    """The status and the body, whatever the status is. ``name`` is what a person calls it."""
    try:
        with (
            httpx.Client(timeout=SECONDS, transport=transport, trust_env=False) as client,
            client.stream(method, url, **request) as response,
        ):
            return response.status_code, _read(response, name)
    except httpx.HTTPError as exc:
        log_error("provider_unreachable", provider=name, exception_type=type(exc).__name__)
        raise ProviderError(f"{name} could not be reached. Try again later.") from exc


def fetch(name: str, method: str, url: str, **request: Any) -> bytes:
    status, body = send(name, method, url, **request)
    if status != 200:
        log_error("provider_refused", provider=name, provider_status=status)
        raise ProviderError(refusal(name, status), status)
    return body


def as_json(name: str, body: bytes) -> dict[str, Any]:
    try:
        found = json.loads(body, parse_float=Decimal)
    except (ValueError, RecursionError):
        found = None
    if not isinstance(found, dict):
        raise ProviderError(f"{name} sent an answer that could not be read.")
    return found
