"""Step 10 (written first): the approval content hash binds exactly what the Owner sees (BR7.4)."""

from __future__ import annotations

import hashlib
import json

from app.approval.binding import body_digest, canonical_text, content_hash

CITES = [
    {"documentId": "d1", "page": 1, "location": None, "quotedText": "PO quantity 100"},
    {"documentId": "d2", "page": 1, "location": "top", "quotedText": "Invoice quantity 120"},
]


def h(**overrides) -> str:
    args = dict(
        subject="Quantity query",
        body="Please confirm.",
        attachment_hashes=[],
        citations=CITES,
        recipient="ap@buyer.example.test",
    )
    args.update(overrides)
    return content_hash(**args)


def test_same_inputs_always_give_the_same_64_char_hash() -> None:
    assert h() == h()
    assert len(h()) == 64 and h() == h().lower()


def test_hash_is_the_sha256_of_the_canonical_text() -> None:
    text = canonical_text("Quantity query", "Please confirm.", [], CITES, "ap@buyer.example.test")
    assert h() == hashlib.sha256(text.encode("utf-8")).hexdigest()
    parsed = json.loads(text)
    assert parsed["subject"] == "Quantity query" and parsed["recipient"] == "ap@buyer.example.test"
    assert [c["quotedText"] for c in parsed["citations"]] == [
        "PO quantity 100",
        "Invoice quantity 120",
    ]


def test_any_change_to_what_the_owner_sees_changes_the_hash() -> None:
    base = h()
    assert h(subject="Quantity query!") != base  # tampered subject
    assert h(body="Please confirm it.") != base  # tampered body
    assert h(recipient="other@buyer.example.test") != base  # another recipient
    assert h(attachment_hashes=["a" * 64]) != base  # an attachment
    assert h(citations=CITES[:1]) != base  # a dropped citation
    assert h(citations=list(reversed(CITES))) != base  # citations are in order
    changed = [dict(CITES[0], quotedText="PO quantity 101"), CITES[1]]
    assert h(citations=changed) != base


def test_recipient_case_and_attachment_order_do_not_matter() -> None:
    assert h(recipient="AP@Buyer.Example.test") == h()
    assert h(attachment_hashes=["b" * 64, "a" * 64]) == h(attachment_hashes=["a" * 64, "b" * 64])


def test_fields_cannot_be_shifted_into_each_other() -> None:
    assert h(subject="ab", body="c") != h(subject="a", body="bc")


def test_non_ascii_text_is_hashed_as_utf8() -> None:
    assert h(body="कृपया मात्रा की पुष्टि करें") != h()
    assert len(h(body="कृपया")) == 64


def test_body_digest_is_stable_and_order_independent_of_dict_keys() -> None:
    a = body_digest(
        {
            "selectedContactId": "c",
            "contentHash": "h",
            "caseContentVersion": 3,
            "addressChecked": True,
        }
    )
    b = body_digest(
        {
            "addressChecked": True,
            "caseContentVersion": 3,
            "contentHash": "h",
            "selectedContactId": "c",
        }
    )
    assert a == b and len(a) == 64
    assert a != body_digest(
        {
            "selectedContactId": "c",
            "contentHash": "h",
            "caseContentVersion": 4,
            "addressChecked": True,
        }
    )
