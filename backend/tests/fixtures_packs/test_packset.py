"""BR1.1 to BR1.5, NFR5.1: pack-set rules over plain descriptions (written after the module)."""

import dataclasses

from fixture_checks import packset
from fixture_checks.packset import DocInfo, PackInfo

CATALOGUE = [
    ("pk01-clean-match-en", "clean-match", "english"),
    ("pk02-quantity-mismatch-en", "quantity-mismatch", "english"),
    ("pk03-price-mismatch-en", "price-mismatch", "english"),
    ("pk04-missing-document-en", "missing-document", "english"),
    ("pk05-po-reference-or-expiry-en", "po-reference-or-expiry", "english"),
    ("pk06-partial-delivery-en", "partial-delivery-split-or-partial-payment", "english"),
    ("pk07-differing-descriptions-mixed", "differing-descriptions-or-units", "mixed"),
    ("pk08-conflicting-email-mixed", "conflicting-email", "mixed"),
    ("pk09-clean-match-hi", "clean-match", "hindi"),
    ("pk10-quantity-mismatch-mixed", "quantity-mismatch", "mixed"),
]
IDS = [c[0] for c in CATALOGUE]
FORMAT_FOR = {
    "pk03-price-mismatch-en": "image-png",
    "pk07-differing-descriptions-mixed": "scanned-pdf",
    "pk10-quantity-mismatch-mixed": "csv",
    "pk04-missing-document-en": "text",
}


def make_pack(pack_id, scenario, language, state="review-pending"):
    devanagari = 5 if language in ("hindi", "mixed") else 0
    docs = [
        DocInfo(f"d{n}.pdf", "text-pdf", 20_000, 1, devanagari if n == 0 else 0) for n in range(3)
    ]
    extra = FORMAT_FOR.get(pack_id)
    if extra:
        docs.append(DocInfo(f"x.{extra}", extra, 30_000, 1, 0))
    names = {d.document_id for d in docs} | {"ground-truth.yaml"}
    return PackInfo(pack_id, pack_id, scenario, language, state, tuple(docs), frozenset(names))


def good_set():
    return [make_pack(*c) for c in CATALOGUE]


def check(packs, folders=None, catalogue=IDS):
    return packset.check_pack_set(
        packs, catalogue, folders if folders is not None else {p.folder for p in packs}
    )


def replace(packs, target, **changes):
    return [dataclasses.replace(p, **changes) if p.pack_id == target else p for p in packs]


def test_the_catalogue_set_is_valid():
    assert check(good_set()) == []


def test_pack_count_catalogue_and_folders():
    packs = good_set()
    findings = check(packs[:7], catalogue=IDS)
    assert "index lists 7 packs, expected 8 to 12" in findings
    assert "catalogue pack missing from the index: pk08-conflicting-email-mixed" in findings
    extra = packs + [make_pack("pk11-clean-match-en", "clean-match", "english")]
    assert "pack id not in the catalogue: pk11-clean-match-en" in check(extra)
    assert "index lists a pack id twice" in check(packs + [packs[0]])
    assert "folder not in the index: pk99-stray-en" in check(
        packs, folders={p.folder for p in packs} | {"pk99-stray-en"}
    )
    too_many = packs + [
        make_pack(f"pk{n}-clean-match-en", "clean-match", "english") for n in (11, 12, 13)
    ]
    assert "index lists 13 packs, expected 8 to 12" in check(too_many)


def test_a_retired_pack_does_not_count_towards_the_set():
    packs = replace(good_set(), "pk01-clean-match-en", review_state="retired")
    findings = check(packs)
    assert "index lists 9 packs, expected 8 to 12" not in findings
    assert "catalogue pack missing from the index: pk01-clean-match-en" in findings
    assert "scenario has no pack: clean-match" not in findings  # pk09 is clean-match too


def test_every_scenario_needs_a_reviewed_or_pending_pack():
    packs = replace(good_set(), "pk03-price-mismatch-en", review_state="draft")
    assert check(packs) == ["scenario has no pack: price-mismatch"]


def test_identity_folder_id_pattern_suffix_and_enums():
    packs = good_set()
    findings = check(
        replace(packs, "pk01-clean-match-en", folder="other"), folders={p.folder for p in packs}
    )
    assert "pk01-clean-match-en: folder name differs from the pack id" in findings
    bad_id = replace(packs, "pk01-clean-match-en", pack_id="PK1 clean")
    assert "PK1 clean: pack id does not follow pkNN-<scenario-words>-<lang>" in check(bad_id)
    wrong_suffix = replace(packs, "pk01-clean-match-en", language="hindi")
    assert "pk01-clean-match-en: pack id suffix differs from the language" in check(wrong_suffix)
    unknown = replace(
        packs, "pk02-quantity-mismatch-en", scenario="nope", language="klingon", review_state="odd"
    )
    findings = check(unknown)
    assert "pk02-quantity-mismatch-en: unknown scenario" in findings
    assert "pk02-quantity-mismatch-en: unknown language" in findings
    assert "pk02-quantity-mismatch-en: unknown reviewState" in findings


def test_documents_count_formats_sizes_pages_and_files_on_disk():
    packs = good_set()
    pack = next(p for p in packs if p.pack_id == "pk01-clean-match-en")
    two = replace(
        packs,
        pack.pack_id,
        documents=pack.documents[:2],
        files_on_disk=frozenset({"d0.pdf", "d1.pdf", "ground-truth.yaml"}),
    )
    assert "pk01-clean-match-en: 2 documents, expected 3 to 5" in check(two)
    six = tuple(DocInfo(f"d{n}.pdf", "text-pdf", 10, 1, 0) for n in range(6))
    findings = check(
        replace(
            packs,
            pack.pack_id,
            documents=six,
            files_on_disk=frozenset({d.document_id for d in six} | {"ground-truth.yaml"}),
        )
    )
    assert "pk01-clean-match-en: 6 documents, expected 3 to 5" in findings
    dup = (pack.documents[0], pack.documents[0], pack.documents[1])
    assert "pk01-clean-match-en: duplicate document names" in check(
        replace(packs, pack.pack_id, documents=dup)
    )
    odd = (
        DocInfo("d0.pdf", "docx", 11 * 1024 * 1024, 1, 0),
        DocInfo("d1.pdf", "text-pdf", 2 * 1024 * 1024, 9, 0),
        pack.documents[2],
    )
    findings = check(replace(packs, pack.pack_id, documents=odd))
    assert "pk01-clean-match-en/d0.pdf: format is not accepted" in findings
    assert "pk01-clean-match-en/d0.pdf: over the 10 MB upload limit" in findings
    assert "pk01-clean-match-en/d1.pdf: over the 1 MB working target" in findings
    assert "pk01-clean-match-en/d1.pdf: pages outside 1 to 5" in findings
    stray = replace(packs, pack.pack_id, files_on_disk=pack.files_on_disk | {"notes.txt"})
    assert "pk01-clean-match-en: file on disk that the index does not list: notes.txt" in check(
        stray
    )
    missing = replace(packs, pack.pack_id, files_on_disk=frozenset({"d0.pdf", "d1.pdf", "d2.pdf"}))
    assert "pk01-clean-match-en: file listed but not on disk: ground-truth.yaml" in check(missing)


def test_language_must_equal_what_the_documents_show_and_four_packs_need_hindi():
    packs = good_set()
    english_with_hindi = replace(
        packs,
        "pk01-clean-match-en",
        documents=(DocInfo("d0.pdf", "text-pdf", 1, 1, 3),) + packs[0].documents[1:],
    )
    assert "pk01-clean-match-en: marked english but a document holds Devanagari text" in check(
        english_with_hindi
    )
    stripped = replace(
        packs,
        "pk09-clean-match-hi",
        documents=tuple(dataclasses.replace(d, devanagari_chars=0) for d in packs[8].documents),
    )
    findings = check(stripped)
    assert "pk09-clean-match-hi: marked hindi but no document holds Devanagari text" in findings
    assert "3 packs hold Hindi text, expected at least 4" in findings


def test_every_accepted_input_type_must_appear_and_the_total_size_is_bounded():
    packs = good_set()
    plain = [
        dataclasses.replace(
            p, documents=tuple(dataclasses.replace(d, format="text-pdf") for d in p.documents)
        )
        for p in packs
    ]
    findings = check(plain)
    assert "no pack has a scanned-pdf document" in findings
    assert "no pack has a image-png or image-jpeg document" in findings
    assert "no pack has a csv document" in findings
    assert "no pack has a text document" in findings
    big = [
        dataclasses.replace(
            p, documents=tuple(dataclasses.replace(d, size_bytes=900_000) for d in p.documents)
        )
        for p in packs
    ]
    assert "golden set is over the 20 MB working target" in check(big)


def test_count_devanagari_counts_the_block_only():
    assert packset.count_devanagari("abc 123 हेक्स बोल्ट") == 10
    assert packset.count_devanagari("English only 123") == 0
    assert packset.count_devanagari("") == 0
