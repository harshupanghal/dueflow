"""BR4.1 to BR4.3, NFR2.3, NFR2.7: pack hash, sign-off, usable packs, font hash (written before the module)."""

import hashlib

import pytest

from fixture_checks import review

# U15 recomputes this exact construction: one line per file, sorted by path, "<path> TAB <sha256> LF".
GOLDEN_FILES = {
    "po.pdf": "6199aecf23aba7e87b2dafb8b4915260da85e3cf53568197b7e451982392fb8e",
    "invoice.pdf": "89270a50341bb8e83734ee062603c63c219320ed4a40fb9fb8c2792358548e8a",
    "ground-truth.yaml": "e294affa6863e16fbecdff7cffbaf1237a8f2ee2ab2805bb3cacc7fc16d079b2",
}
GOLDEN_PACK_HASH = "552928931f440cecb2aa9f27ed0dba3055913a66df108da73ef5b86b2f61613d"


def reviewed(hash_value=GOLDEN_PACK_HASH, **over):
    entry = {
        "packId": "pk01-clean-match-en",
        "reviewState": "reviewed",
        "reviewedBy": "A. Reviewer",
        "reviewedOn": "2026-12-09",
        "reviewedHash": hash_value,
    }
    entry.update(over)
    return entry


def test_pack_hash_golden_value_is_fixed():
    assert review.pack_hash(GOLDEN_FILES) == GOLDEN_PACK_HASH


def test_pack_hash_is_the_documented_construction_and_independent_of_order():
    text = "".join(
        f"{p}\t{GOLDEN_FILES[p]}\n" for p in ("ground-truth.yaml", "invoice.pdf", "po.pdf")
    )
    assert hashlib.sha256(text.encode()).hexdigest() == GOLDEN_PACK_HASH
    shuffled = dict(reversed(list(GOLDEN_FILES.items())))
    assert review.pack_hash(shuffled) == GOLDEN_PACK_HASH


def test_one_changed_byte_or_a_renamed_or_added_file_changes_the_hash():
    changed = {**GOLDEN_FILES, "po.pdf": "0" * 64}
    assert review.pack_hash(changed) != GOLDEN_PACK_HASH
    renamed = {("po2.pdf" if k == "po.pdf" else k): v for k, v in GOLDEN_FILES.items()}
    assert review.pack_hash(renamed) != GOLDEN_PACK_HASH
    assert review.pack_hash({**GOLDEN_FILES, "extra.txt": "1" * 64}) != GOLDEN_PACK_HASH


def test_pack_hash_refuses_a_path_or_hash_that_would_make_the_lines_ambiguous():
    for bad in ({"a\tb": "1" * 64}, {"a\nb": "1" * 64}, {"a": "xyz"}, {"a": "A" * 64}):
        with pytest.raises(review.ReviewError):
            review.pack_hash(bad)


def test_reviewed_pack_with_matching_hash_is_usable_and_a_changed_one_falls_back():
    assert review.effective_state(reviewed(), GOLDEN_PACK_HASH) == "reviewed"
    assert review.is_usable(reviewed(), GOLDEN_PACK_HASH)
    # edit one byte of a document, then one value of ground truth: both give a different hash
    for field, new in (("po.pdf", "f" * 64), ("ground-truth.yaml", "e" * 64)):
        current = review.pack_hash({**GOLDEN_FILES, field: new})
        assert review.effective_state(reviewed(), current) == "review-pending"
        assert not review.is_usable(reviewed(), current)


def test_other_states_are_never_usable_and_keep_their_state():
    for state in ("draft", "review-pending", "retired"):
        entry = {"packId": "p", "reviewState": state}
        assert review.effective_state(entry, GOLDEN_PACK_HASH) == state
        assert not review.is_usable(entry, GOLDEN_PACK_HASH)


def test_signoff_needs_a_named_person_a_date_and_a_hash():
    assert review.check_review_entry(reviewed()) == []
    findings = review.check_review_entry(reviewed(reviewedBy="", reviewedOn=None))
    assert "reviewed pack has no reviewedBy" in findings
    assert "reviewed pack has no reviewedOn" in findings
    assert "reviewed pack has no reviewedHash" in review.check_review_entry(
        reviewed(hash_value=None)
    )
    assert "reviewedHash is not a SHA-256" in review.check_review_entry(reviewed(hash_value="xyz"))
    pending = {"packId": "p", "reviewState": "review-pending", "reviewedBy": "X"}
    assert review.check_review_entry(pending) == [
        "review sign-off fields on a pack that is not reviewed"
    ]
    assert review.check_review_entry({"reviewState": "approved"}) == ["unknown reviewState"]
    assert review.check_review_entry({"reviewState": "draft"}) == []


def test_usable_summary_counts_skips_and_gate_measurability():
    entries = [reviewed(packId=f"pk{n:02d}") for n in range(1, 9)]
    current = {e["packId"]: GOLDEN_PACK_HASH for e in entries}
    summary = review.usable_summary(entries, current)
    assert len(summary.usable) == 8 and summary.measurable and summary.skipped == {}
    current["pk01"] = "0" * 64
    summary = review.usable_summary(entries, current)
    assert summary.skipped == {"pk01": "review-pending"}
    assert not summary.measurable  # fewer than 8 usable: never "passed"
    del current["pk02"]
    assert review.usable_summary(entries, current).skipped["pk02"] == "not on disk"
    draft = review.usable_summary(
        [{"packId": "d", "reviewState": "draft"}], {"d": GOLDEN_PACK_HASH}
    )
    assert draft.skipped == {"d": "draft"}


def test_state_transitions_follow_the_state_machine():
    ok = [
        ("draft", "review-pending"),
        ("review-pending", "reviewed"),
        ("review-pending", "draft"),
        ("reviewed", "review-pending"),
        ("reviewed", "retired"),
        ("review-pending", "retired"),
    ]
    for old, new in ok:
        assert review.transition_ok(old, new)
    for old, new in [
        ("draft", "reviewed"),
        ("retired", "draft"),
        ("retired", "reviewed"),
        ("reviewed", "draft"),
        ("draft", "retired"),
        ("x", "draft"),
    ]:
        assert not review.transition_ok(old, new)


def test_font_hash_comparison():
    digest = "a" * 64
    assert review.font_hash_matches(digest, f"{digest}  Font.ttf\n", "Font.ttf")
    assert not review.font_hash_matches("b" * 64, f"{digest}  Font.ttf\n", "Font.ttf")
    assert not review.font_hash_matches(digest, f"{digest}  Other.ttf\n", "Font.ttf")
    assert not review.font_hash_matches(digest, "not a hash line", "Font.ttf")
    assert not review.font_hash_matches(digest, f"{digest}  Font.ttf\nsecond line\n", "Font.ttf")
