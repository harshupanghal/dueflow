"""Google Gemini adapter for field extraction (C7), over HTTPS with the standard library.

Same gate, retries and output check as the other hosted provider. The key travels in a header, never
in the address, and neither it nor any document text is logged.
"""

from __future__ import annotations

import json
import random
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from decimal import Decimal
from typing import Any

from app.extraction.provider import (
    SYSTEM_PROMPT,
    TIMEOUT_SECONDS,
    HostedExtractor,
    Usage,
    user_message,
)
from app.platform.context import Clock, utc_now

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
Post = Callable[[str, dict[str, str], bytes, float], bytes]


def _post(url: str, headers: dict[str, str], body: bytes, timeout: float) -> bytes:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")  # noqa: S310
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - fixed https host
        data: bytes = response.read()
    return data


class GeminiExtractor(HostedExtractor):
    """One ``generateContent`` call per document: no tools, JSON text back."""

    # "High demand" refusals (503) last longer than a couple of seconds, so wait longer.
    retry_waits = (3.0, 10.0, 25.0)

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        post: Post = _post,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = random.random,
        now: Clock = utc_now,
    ) -> None:
        self._api_key, self.model, self.post = api_key, model, post
        self.sleep, self.jitter, self.now = sleep, jitter, now

    def _classify(self, exc: Exception) -> str:
        if isinstance(exc, urllib.error.HTTPError):
            return "unavailable" if exc.code in (408, 409, 429) or exc.code >= 500 else "refused"
        if isinstance(exc, TimeoutError):
            return "timeout"
        return "unavailable"

    def _call_once(self, document_type: str, pages: Sequence[str]) -> tuple[str, Usage]:
        request: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [{"role": "user", "parts": [{"text": user_message(document_type, pages)}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0,
                "thinkingConfig": {"thinkingLevel": "low"},
            },
        }
        raw = self.post(
            f"{BASE_URL}/{self.model}:generateContent",
            {"Content-Type": "application/json", "x-goog-api-key": self._api_key},
            json.dumps(request).encode(),
            TIMEOUT_SECONDS,
        )
        # An unexpected shape gives empty text, which the shared check reports as invalid output.
        try:
            payload = json.loads(raw)
            parts = payload["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            tokens = int(payload.get("usageMetadata", {}).get("totalTokenCount", 0))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            text, tokens = "", 0
        # No price table is kept for this provider, so the estimate is zero.
        return text, Usage(calls=1, tokens=tokens, estimated_cost=Decimal("0"))
