"""The Gemini adapter against a fake transport; no network and no real key."""

from __future__ import annotations

import json
import urllib.error
from typing import Any

import pytest

from app.extraction.gemini import GeminiExtractor
from app.extraction.provider import AiError, AiGateProof
from app.platform.context import utc_now

GOOD = {
    "values": [
        {
            "fieldKey": "poReference",
            "rawValue": "PO-1",
            "page": 1,
            "quotedText": "PO PO-1",
            "confidence": 0.9,
        }
    ],
    "unresolved": [],
}


def reply(text: str) -> bytes:
    return json.dumps(
        {
            "candidates": [{"content": {"parts": [{"text": text}]}}],
            "usageMetadata": {"totalTokenCount": 42},
        }
    ).encode()


def run(post: Any) -> Any:
    extractor = GeminiExtractor("test-key", "test-model", post=post, sleep=lambda _s: None)
    return extractor.extract_fields(AiGateProof("w", utc_now()), "po", ["PO PO-1"])


def http_error(code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError("https://example.test", code, "x", {}, None)  # type: ignore[arg-type]


def test_key_goes_in_a_header_and_the_answer_is_parsed() -> None:
    seen: list[tuple[str, dict[str, str], bytes]] = []

    def post(url: str, headers: dict[str, str], body: bytes, _timeout: float) -> bytes:
        seen.append((url, headers, body))
        return reply(json.dumps(GOOD))

    out = run(post)
    url, headers, body = seen[0]
    assert url.endswith("/test-model:generateContent") and "test-key" not in url
    assert headers["x-goog-api-key"] == "test-key" and b"[page 1]" in body
    assert out.values[0].raw_value == "PO-1" and out.usage.tokens == 42


@pytest.mark.parametrize(
    ("failure", "kind", "calls"),
    [
        (http_error(429), "unavailable", 4),
        (http_error(503), "unavailable", 4),
        (http_error(403), "refused", 1),
        (TimeoutError(), "timeout", 4),
        (urllib.error.URLError("down"), "unavailable", 4),
    ],
)
def test_failures_are_classified_and_retried(failure: Exception, kind: str, calls: int) -> None:
    attempts: list[int] = []

    def post(*_args: Any) -> bytes:
        attempts.append(1)
        raise failure

    with pytest.raises(AiError) as caught:
        run(post)
    assert caught.value.kind == kind and len(attempts) == calls


@pytest.mark.parametrize("raw", [b"{}", b"not json", reply("not json"), b'{"candidates": []}'])
def test_an_unexpected_answer_is_invalid_output(raw: bytes) -> None:
    with pytest.raises(AiError) as caught:
        run(lambda *_args: raw)
    assert caught.value.kind == "invalid_output"
