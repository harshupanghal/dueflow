"""Approval binding (BR7.4, NFR10.3): the content hash covers exactly what the Owner sees, for one
recipient. Pure and deterministic: the same inputs always give the same SHA-256.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

CANONICAL_VERSION = 1


def canonical_text(
    subject: str,
    body: str,
    attachment_hashes: Sequence[str],
    citations: Sequence[Mapping[str, Any]],
    recipient: str,
) -> str:
    """Fixed canonical JSON: sorted keys, sorted attachment hashes, citations in order, lower-cased address."""
    payload = {
        "v": CANONICAL_VERSION,
        "subject": subject,
        "body": body,
        "attachments": sorted(attachment_hashes),
        "citations": [
            {
                "documentId": c.get("documentId"),
                "page": c.get("page"),
                "location": c.get("location"),
                "quotedText": c.get("quotedText"),
            }
            for c in citations
        ],
        "recipient": recipient.lower(),
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(
    *,
    subject: str,
    body: str,
    attachment_hashes: Sequence[str],
    citations: Sequence[Mapping[str, Any]],
    recipient: str,
) -> str:
    text = canonical_text(subject, body, attachment_hashes, citations, recipient)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def body_digest(body: Mapping[str, Any]) -> str:
    """Digest of the approve request body, so the same key with the same body returns the first result."""
    text = json.dumps(dict(body), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
