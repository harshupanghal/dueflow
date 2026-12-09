"""Pack hash, sign-off and usable-pack rules (BR4.1 to BR4.3, NFR2.3, NFR2.7). Pure.

The pack hash is the SHA-256 of one text made of a line per file, sorted by relative path in byte order:
``<path> TAB <file SHA-256> LF``, over the documents and ``ground-truth.yaml``. U15 recomputes it with
the same construction (a golden-value test fixes it). The stored value is ``reviewedHash`` in INDEX.yaml.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

MIN_USABLE_PACKS = 8
STATES = frozenset({"draft", "review-pending", "reviewed", "retired"})
_SHA256 = re.compile(r"[0-9a-f]{64}")
_TRANSITIONS = frozenset(
    {
        ("draft", "review-pending"),
        ("review-pending", "reviewed"),
        ("review-pending", "draft"),
        ("reviewed", "review-pending"),
        ("reviewed", "retired"),
        ("review-pending", "retired"),
    }
)


class ReviewError(ValueError):
    """A path or hash cannot be part of the pack-hash text."""


def pack_hash(file_hashes: Mapping[str, str]) -> str:
    """SHA-256 over the sorted ``<path> TAB <sha256> LF`` lines of the pack's files."""
    lines: list[bytes] = []
    for path in sorted(file_hashes, key=lambda p: p.encode("utf-8")):
        digest = file_hashes[path]
        if "\t" in path or "\n" in path:
            raise ReviewError("path holds a tab or line feed")
        if _SHA256.fullmatch(digest) is None:
            raise ReviewError("file hash is not a lower-case SHA-256")
        lines.append(f"{path}\t{digest}\n".encode())
    return hashlib.sha256(b"".join(lines)).hexdigest()


def effective_state(entry: Mapping[str, object], current_hash: str) -> str:
    """The state that counts now: a reviewed pack whose files changed is review-pending again (BR4.3)."""
    state = str(entry.get("reviewState"))
    if state == "reviewed" and entry.get("reviewedHash") != current_hash:
        return "review-pending"
    return state


def is_usable(entry: Mapping[str, object], current_hash: str) -> bool:
    return effective_state(entry, current_hash) == "reviewed"


def check_review_entry(entry: Mapping[str, object]) -> list[str]:
    """Sign-off fields of one index entry (BR4.1): present for reviewed, absent for every other state."""
    state = entry.get("reviewState")
    if not isinstance(state, str) or state not in STATES:
        return ["unknown reviewState"]
    sign_off = ("reviewedBy", "reviewedOn", "reviewedHash")
    if state != "reviewed":
        return (
            ["review sign-off fields on a pack that is not reviewed"]
            if any(entry.get(k) for k in sign_off)
            else []
        )
    findings = [f"reviewed pack has no {name}" for name in sign_off if not entry.get(name)]
    digest = entry.get("reviewedHash")
    if digest and not (isinstance(digest, str) and _SHA256.fullmatch(digest)):
        findings.append("reviewedHash is not a SHA-256")
    return findings


class UsableSummary(NamedTuple):
    usable: list[str]
    skipped: dict[str, str]
    measurable: bool


def usable_summary(
    entries: Sequence[Mapping[str, object]], current_hashes: Mapping[str, str]
) -> UsableSummary:
    """Which packs count for evaluation, which are skipped and why, and whether the gate is measurable."""
    usable: list[str] = []
    skipped: dict[str, str] = {}
    for entry in entries:
        pack_id = str(entry.get("packId"))
        current = current_hashes.get(pack_id)
        if current is None:
            skipped[pack_id] = "not on disk"
            continue
        state = effective_state(entry, current)
        if state == "reviewed":
            usable.append(pack_id)
        else:
            skipped[pack_id] = state
    return UsableSummary(usable, skipped, len(usable) >= MIN_USABLE_PACKS)


def transition_ok(old: str, new: str) -> bool:
    return (old, new) in _TRANSITIONS


def font_hash_matches(actual_sha256: str, hash_file_text: str, file_name: str) -> bool:
    """Compare a font's SHA-256 with the one-line hash file ``<sha256>  <file name>``."""
    lines = hash_file_text.splitlines()
    if len(lines) != 1:
        return False
    match = re.fullmatch(r"([0-9a-f]{64}) {2}(.+)", lines[0])
    return match is not None and match.group(2) == file_name and match.group(1) == actual_sha256
