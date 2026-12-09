"""Pack-set rules (BR1.1 to BR1.5, NFR5.1). Pure: plain descriptions of the packs go in, findings out.

The reader layer describes each pack (its index row, its files and sizes, the Devanagari characters in
its documents); nothing here touches a file.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from fixture_checks.groundtruth import LANGUAGES, SCENARIOS

MIN_PACKS = 8
MAX_PACKS = 12
MIN_DOCUMENTS = 3
MAX_DOCUMENTS = 5
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # FR4.4 upload limit
WORKING_DOCUMENT_BYTES = 1024 * 1024  # NFR5.1 working target
WORKING_TOTAL_BYTES = 20 * 1024 * 1024  # NFR5.1 working target for the whole golden set
MIN_HINDI_PACKS = 4
FORMATS = frozenset({"text-pdf", "scanned-pdf", "image-png", "image-jpeg", "csv", "text"})
REQUIRED_FORMATS = (("scanned-pdf",), ("image-png", "image-jpeg"), ("csv",), ("text",))
GROUND_TRUTH_FILE = "ground-truth.yaml"
_STATES = frozenset({"draft", "review-pending", "reviewed", "retired"})
_PACK_ID = re.compile(r"pk[0-9]{2}-[a-z0-9]+(-[a-z0-9]+)*-(en|hi|mixed)")
_LANGUAGE_SUFFIX = {"english": "en", "hindi": "hi", "mixed": "mixed"}
_COVERING_STATES = frozenset({"reviewed", "review-pending"})


@dataclass(frozen=True)
class DocInfo:
    document_id: str
    format: str
    size_bytes: int
    pages: int
    devanagari_chars: int


@dataclass(frozen=True)
class PackInfo:
    pack_id: str
    folder: str
    scenario: str
    language: str
    review_state: str
    documents: tuple[DocInfo, ...]
    files_on_disk: frozenset[str]


def count_devanagari(text: str) -> int:
    """Characters of the Devanagari block (U+0900 to U+097F)."""
    return sum(1 for char in text if "ऀ" <= char <= "ॿ")


def _check_documents(pack: PackInfo) -> list[str]:
    findings: list[str] = []
    who = pack.pack_id
    count = len(pack.documents)
    if not MIN_DOCUMENTS <= count <= MAX_DOCUMENTS:
        findings.append(f"{who}: {count} documents, expected {MIN_DOCUMENTS} to {MAX_DOCUMENTS}")
    names = [d.document_id for d in pack.documents]
    if len(set(names)) != len(names):
        findings.append(f"{who}: duplicate document names")
    for doc in pack.documents:
        if doc.format not in FORMATS:
            findings.append(f"{who}/{doc.document_id}: format is not accepted")
        if doc.size_bytes > MAX_DOCUMENT_BYTES:
            findings.append(f"{who}/{doc.document_id}: over the 10 MB upload limit")
        elif doc.size_bytes > WORKING_DOCUMENT_BYTES:
            findings.append(f"{who}/{doc.document_id}: over the 1 MB working target")
        if not 1 <= doc.pages <= MAX_DOCUMENTS:
            findings.append(f"{who}/{doc.document_id}: pages outside 1 to 5")
    expected_files = {*names, GROUND_TRUTH_FILE}
    findings += [
        f"{who}: file listed but not on disk: {n}"
        for n in sorted(expected_files - pack.files_on_disk)
    ]
    findings += [
        f"{who}: file on disk that the index does not list: {n}"
        for n in sorted(pack.files_on_disk - expected_files)
    ]
    return findings


def _check_identity(pack: PackInfo) -> list[str]:
    findings: list[str] = []
    who = pack.pack_id
    if pack.folder != pack.pack_id:
        findings.append(f"{who}: folder name differs from the pack id")
    if _PACK_ID.fullmatch(pack.pack_id) is None:
        findings.append(f"{who}: pack id does not follow pkNN-<scenario-words>-<lang>")
    elif pack.language in _LANGUAGE_SUFFIX and not pack.pack_id.endswith(
        "-" + _LANGUAGE_SUFFIX[pack.language]
    ):
        findings.append(f"{who}: pack id suffix differs from the language")
    if pack.scenario not in SCENARIOS:
        findings.append(f"{who}: unknown scenario")
    if pack.language not in LANGUAGES:
        findings.append(f"{who}: unknown language")
    if pack.review_state not in _STATES:
        findings.append(f"{who}: unknown reviewState")
    return findings


def _check_language(pack: PackInfo) -> bool:
    return sum(d.devanagari_chars for d in pack.documents) > 0


def check_pack_set(
    packs: Sequence[PackInfo], catalogue_ids: Sequence[str], folders_on_disk: Collection[str]
) -> list[str]:
    """Check the whole set: counts, catalogue, scenarios, Hindi, formats, sizes, folders (BR1, NFR5.1)."""
    findings: list[str] = []
    live = [p for p in packs if p.review_state != "retired"]
    if not MIN_PACKS <= len(live) <= MAX_PACKS:
        findings.append(f"index lists {len(live)} packs, expected {MIN_PACKS} to {MAX_PACKS}")
    listed = [p.pack_id for p in live]
    findings += [f"pack id not in the catalogue: {n}" for n in listed if n not in catalogue_ids]
    findings += [
        f"catalogue pack missing from the index: {n}" for n in catalogue_ids if n not in listed
    ]
    if len(set(listed)) != len(listed):
        findings.append("index lists a pack id twice")
    indexed_folders = {p.folder for p in packs}
    findings += [
        f"folder not in the index: {n}" for n in sorted(set(folders_on_disk) - indexed_folders)
    ]
    covered = {p.scenario for p in packs if p.review_state in _COVERING_STATES}
    findings += [f"scenario has no pack: {s}" for s in sorted(SCENARIOS - covered)]
    hindi_packs = 0
    for pack in packs:
        findings += _check_identity(pack)
        findings += _check_documents(pack)
        has_devanagari = _check_language(pack)
        if pack.language == "english" and has_devanagari:
            findings.append(f"{pack.pack_id}: marked english but a document holds Devanagari text")
        elif pack.language in ("hindi", "mixed"):
            if has_devanagari:
                hindi_packs += 1
            else:
                findings.append(
                    f"{pack.pack_id}: marked {pack.language} but no document holds Devanagari text"
                )
    if hindi_packs < MIN_HINDI_PACKS:
        findings.append(f"{hindi_packs} packs hold Hindi text, expected at least {MIN_HINDI_PACKS}")
    present = {d.format for p in packs for d in p.documents}
    for options in REQUIRED_FORMATS:
        if not present.intersection(options):
            findings.append(f"no pack has a {' or '.join(options)} document")
    total = sum(d.size_bytes for p in packs for d in p.documents)
    if total > WORKING_TOTAL_BYTES:
        findings.append("golden set is over the 20 MB working target")
    return findings
