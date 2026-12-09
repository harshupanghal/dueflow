"""Whole-pack tests over the 10 committed packs, with broken variants made in temporary copies (Step 9).

The committed packs are read-only inputs. Every refusal is proved to fire on a copy that has been
damaged on purpose, so a check that silently stopped working would fail here.
"""

from __future__ import annotations

import shutil
import subprocess
import time
import warnings
from datetime import date
from pathlib import Path

import pytest

from fixture_checks import groundtruth, readers, register, repoguard, review, uploads
from fixture_checks import identifiers as ids

from .packchecks import NOT_PACK_FOLDERS, PACKS_ROOT, REPO_ROOT, load_tool, run_pack_checks

INDEX = PACKS_ROOT / "INDEX.yaml"
CANARY = "CANARY-7f3a91c2-do-not-print"
# Files the person owns that are document types outside the packs: the project brief and its catalog copy.
# This allowlist is the controller's (NFR3.2 layer 6d); a new entry is a controller decision.
REPO_ALLOWED_PATHS = frozenset(
    {
        "docs/context/source/DueFlow_FDE_Project_Brief.docx",
        "aidlc/spaces/default/knowledge/documents/DueFlow_FDE_Project_Brief.docx",
    }
)
REPO_ALLOWED_PREFIXES = ("data/fixtures/packs/", "data/fixtures/u1/", "data/fixtures/fonts/")
# Catalogue of functional-spec.md: (ruleId, outcome, lineRef). Rows marked "added" are consequences that follow
# from the numbers (BR3.4: every result not listed is expected to pass); the catalogue table did not list them.
CATALOGUE_EXCEPTIONS = {
    "pk01-clean-match-en": set(),
    "pk02-quantity-mismatch-en": {
        ("PO_INVOICE_QUANTITY", "fail", "L1"),
        ("INVOICE_DELIVERY_QUANTITY", "fail", "L1"),
        ("INVOICE_RECEIPT_QUANTITY", "fail", "L1"),
        ("PO_INVOICE_LINE_TOTAL", "fail", "L1"),  # added
        ("PO_INVOICE_TOTAL", "fail", None),  # added
    },
    "pk03-price-mismatch-en": {
        ("PO_INVOICE_UNIT_PRICE", "fail", "L1"),
        ("PO_INVOICE_LINE_TOTAL", "fail", "L1"),
        ("PO_INVOICE_TOTAL", "fail", None),
    },
    "pk04-missing-document-en": {("INVOICE_DELIVERY_QUANTITY", "cannot-determine", None)},
    "pk05-po-reference-or-expiry-en": {
        ("PO_INVOICE_REFERENCE", "fail", None),
        ("DATE_PO_VALIDITY", "fail", None),
    },
    "pk06-partial-delivery-en": {
        ("REVIEW_PARTIAL_DELIVERY", "review", None),
        ("REVIEW_PARTIAL_PAYMENT", "review", None),
    },
    "pk07-differing-descriptions-mixed": {("PO_INVOICE_QUANTITY", "cannot-determine", "L2")},
    "pk08-conflicting-email-mixed": {("INVOICE_RECEIPT_QUANTITY", "cannot-determine", "L1")},
    "pk09-clean-match-hi": set(),
    "pk10-quantity-mismatch-mixed": {
        ("PO_INVOICE_QUANTITY", "fail", "L2"),
        ("INVOICE_DELIVERY_QUANTITY", "fail", "L2"),
        ("PO_INVOICE_LINE_TOTAL", "fail", "L2"),  # added
        ("PO_INVOICE_TOTAL", "fail", None),  # added
        ("INVOICE_RECEIPT_QUANTITY", "fail", "L2"),  # added
    },
}


def load_index() -> dict:
    index = readers.read_yaml(INDEX)
    assert isinstance(index, dict)
    return index


def copy_packs(tmp_path: Path) -> Path:
    target = tmp_path / "packs"
    shutil.copytree(
        PACKS_ROOT, target, ignore=shutil.ignore_patterns("tools", "__pycache__", "README.md")
    )
    return target


def test_every_check_passes_over_the_ten_packs():
    assert run_pack_checks(PACKS_ROOT) == []


def test_counts_scenarios_languages_formats_and_folders():
    index = load_index()
    packs = index["packs"]
    assert index["indexVersion"] == 1 and len(packs) == 10
    assert sorted(p["packId"] for p in packs) == sorted(CATALOGUE_EXCEPTIONS)
    assert {p["scenario"] for p in packs} == groundtruth.SCENARIOS
    assert sum(1 for p in packs if p["language"] in ("hindi", "mixed")) >= 4
    formats = {d["format"] for p in packs for d in p["documents"]}
    assert {"text-pdf", "scanned-pdf", "image-png", "csv", "text"} <= formats
    assert all(3 <= len(p["documents"]) <= 5 for p in packs)
    on_disk = set(readers.list_folders(PACKS_ROOT)) - NOT_PACK_FOLDERS
    assert on_disk == {p["packId"] for p in packs}


def test_expected_exceptions_equal_the_catalogue_and_clean_packs_list_none():
    for pack in load_index()["packs"]:
        truth = readers.read_yaml(PACKS_ROOT / pack["packId"] / "ground-truth.yaml")
        found = {(e["ruleId"], e["outcome"], e.get("lineRef")) for e in truth["expectedExceptions"]}
        assert found == CATALOGUE_EXCEPTIONS[pack["packId"]], pack["packId"]
        assert truth["writtenBy"] == "person" and truth["packId"] == pack["packId"]


def test_pk01_holds_the_rounding_case_with_the_catalogue_numbers():
    truth = readers.read_yaml(PACKS_ROOT / "pk01-clean-match-en" / "ground-truth.yaml")
    values = {
        v["fieldKey"]: v["expected"] for v in truth["values"] if v["documentId"] == "invoice.pdf"
    }
    assert values["invoice.line.L3.lineTotal"] == "116.55"
    assert values["invoice.line.L3.taxAmount"] == "20.98"  # 20.979 rounded half up
    assert (
        values["invoice.taxableTotal"],
        values["invoice.taxTotal"],
        values["invoice.invoiceTotal"],
    ) == ("15041.55", "2707.48", "17749.03")


def test_pk03_unreadable_grn_number_is_an_abstention_and_not_a_value():
    truth = readers.read_yaml(PACKS_ROOT / "pk03-price-mismatch-en" / "ground-truth.yaml")
    assert truth["abstentionExpected"] == ["receipt.grnNumber"]
    assert "receipt.grnNumber" not in {v["fieldKey"] for v in truth["values"]}
    assert "receipt.receiptDate" in {v["fieldKey"] for v in truth["values"]}


def test_the_scanned_pdf_has_no_text_layer_and_the_text_pdfs_hold_devanagari_where_expected():
    from fixture_checks import pdfreader

    scanned = (PACKS_ROOT / "pk07-differing-descriptions-mixed" / "invoice.pdf").read_bytes()
    assert "".join(pdfreader.read_pdf_pages_text(scanned)).strip() == ""
    hindi = (PACKS_ROOT / "pk09-clean-match-hi" / "po.pdf").read_bytes()
    assert any("ऀ" <= ch <= "ॿ" for ch in "".join(pdfreader.read_pdf_pages_text(hindi)))
    english = (PACKS_ROOT / "pk01-clean-match-en" / "po.pdf").read_bytes()
    assert not any("ऀ" <= ch <= "ॿ" for ch in "".join(pdfreader.read_pdf_pages_text(english)))


def test_all_packs_are_review_pending_and_none_counts_for_evaluation_yet():
    packs = load_index()["packs"]
    assert {p["reviewState"] for p in packs} == {"review-pending"}
    assert not any(p.get("reviewedBy") or p.get("reviewedHash") for p in packs)
    current = {}
    for pack in packs:
        files = readers.list_files(PACKS_ROOT / pack["packId"])
        current[pack["packId"]] = review.pack_hash({f.name: f.sha256 for f in files})
    summary = review.usable_summary(packs, current)
    assert summary.usable == [] and not summary.measurable
    assert set(summary.skipped.values()) == {"review-pending"}


def test_upload_lists_come_from_the_index_and_never_hold_ground_truth():
    for pack in load_index()["packs"]:
        names = uploads.upload_list(pack)
        folder = {f.name for f in readers.list_files(PACKS_ROOT / pack["packId"])}
        assert set(names) == folder - {"ground-truth.yaml"}
        assert uploads.check_upload_list(pack, names) == []
        assert not any(n.lower().startswith("ground-truth") for n in names)


def test_regeneration_twice_gives_identical_files_within_a_minute(tmp_path):
    generate = load_tool("generate")
    started = time.perf_counter()
    generate.generate(tmp_path / "one")
    elapsed = time.perf_counter() - started
    generate.generate(tmp_path / "two")
    assert elapsed < 60  # NFR5.2
    first = {f.name: f.sha256 for f in _all_files(tmp_path / "one")}
    second = {f.name: f.sha256 for f in _all_files(tmp_path / "two")}
    assert (
        first == second and len(first) == 43 + 10 + 1
    )  # 43 documents, 10 ground truths, the index
    committed = {f.name: f.sha256 for f in _all_files(PACKS_ROOT)}
    for (
        name,
        digest,
    ) in first.items():  # data that does not depend on the platform's PDF and zlib output
        if name.endswith((".yaml", ".csv", ".txt")):
            assert committed[name] == digest, name


def _all_files(root: Path) -> list[readers.FileInfo]:
    found = []
    for folder in [
        root,
        *[root / n for n in readers.list_folders(root) if n not in NOT_PACK_FOLDERS],
    ]:
        found += [
            readers.FileInfo(f"{folder.relative_to(root).as_posix()}/{f.name}", f.size, f.sha256)
            for f in readers.list_files(folder)
        ]
    return found


def test_the_generator_writes_only_inside_the_folder_it_is_given(tmp_path):
    generate = load_tool("generate")
    sandbox = tmp_path / "sandbox"
    sandbox.mkdir()
    before = sorted(p.name for p in tmp_path.iterdir())
    generate.generate(sandbox / "out")
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert sorted(p.name for p in sandbox.iterdir()) == ["out"]
    writer = generate.Writer(sandbox / "out")
    for bad in ("../escape.txt", "pk01/../../escape.txt", "/etc/escape.txt"):
        with pytest.raises(SystemExit):
            writer.write(bad, b"x")
    assert not (sandbox / "escape.txt").exists()


def test_the_generator_refuses_a_font_that_differs_from_its_committed_hash(tmp_path, monkeypatch):
    generate = load_tool("generate")
    fonts = tmp_path / "fonts"
    shutil.copytree(REPO_ROOT / "data" / "fixtures" / "fonts", fonts)
    monkeypatch.setattr(generate, "FONT_DIR", fonts)
    assert generate.check_font().name == generate.FONT_FILE
    font = fonts / generate.FONT_FILE
    font.write_bytes(font.read_bytes() + b"\x00")
    with pytest.raises(SystemExit):
        generate.check_font()
    out = tmp_path / "must-stay-empty"
    with pytest.raises(SystemExit):
        generate.generate(out)
    assert not out.exists() or not any(out.iterdir())


def test_the_committed_font_matches_its_hash_file():
    folder = REPO_ROOT / "data" / "fixtures" / "fonts"
    name = "NotoSansDevanagari-Regular.ttf"
    assert review.font_hash_matches(
        readers.sha256_file(folder / name), (folder / (name + ".sha256")).read_text(), name
    )
    assert "SIL Open Font License" in (folder / "OFL.txt").read_text(encoding="utf-8")


def test_editing_one_byte_or_one_value_voids_a_review(tmp_path):
    root = copy_packs(tmp_path)
    folder = root / "pk01-clean-match-en"

    def current():
        return review.pack_hash({f.name: f.sha256 for f in readers.list_files(folder)})

    entry = {
        "packId": "pk01-clean-match-en",
        "reviewState": "reviewed",
        "reviewedBy": "A. Reviewer",
        "reviewedOn": "2026-12-09",
        "reviewedHash": current(),
    }
    assert review.is_usable(entry, current())
    po = folder / "po.pdf"
    original = po.read_bytes()
    po.write_bytes(original[:-1] + b"X")  # one byte of one document
    assert review.effective_state(entry, current()) == "review-pending"
    po.write_bytes(original)
    assert review.is_usable(entry, current())  # restored: usable again
    truth = folder / "ground-truth.yaml"
    truth.write_text(truth.read_text(encoding="utf-8").replace("INR", "USD", 1), encoding="utf-8")
    assert review.effective_state(entry, current()) == "review-pending"


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (
            lambda r: (r / "pk02-quantity-mismatch-en" / "grn.pdf").unlink(),
            "listed but not on disk",
        ),
        (
            lambda r: (r / "pk02-quantity-mismatch-en" / "notes.txt").write_text("x"),
            "file on disk that the index does not list",
        ),
        (lambda r: (r / "pk99-stray-en").mkdir(), "folder not in the index"),
        (
            lambda r: (r / "pk04-missing-document-en" / "buyer-email.txt").write_text(
                "no marker first\n"
            ),
            "first line is not the synthetic marker",
        ),
        (
            lambda r: _edit(
                r / "pk01-clean-match-en" / "ground-truth.yaml",
                "writtenBy: person",
                "writtenBy: model",
            ),
            "writtenBy must be person",
        ),
        (
            lambda r: _edit(
                r / "pk01-clean-match-en" / "ground-truth.yaml",
                "po.line.L1.quantity",
                "po.line.L9.quantity",
            ),
            "differs from the printed value",
        ),
        (
            lambda r: _edit(
                r / "pk01-clean-match-en" / "ground-truth.yaml",
                "expectedExceptions: []",
                "expectedExceptions:\n- ruleId: PO_INVOICE_QUANTITY\n  outcome: fail\n"
                "  citedSources:\n  - documentId: po.pdf\n    page: 1",
            ),
            "clean-match pack lists exceptions",
        ),
        (
            lambda r: _edit(
                r / "pk10-quantity-mismatch-mixed" / "po-lines.csv", "100.00", "101.00"
            ),
            "line total differs",
        ),
        (
            lambda r: _edit(
                r / "INDEX.yaml", "reviewState: review-pending", "reviewState: reviewed"
            ),
            "reviewed pack has no reviewedBy",
        ),
        (
            lambda r: _edit(
                r / "pk03-price-mismatch-en" / "ground-truth.yaml",
                "abstentionExpected:\n- receipt.grnNumber",
                "abstentionExpected:\n- receipt.grnNumber\n- po.poDate",
            ),
            "also a value",
        ),
    ],
)
def test_broken_copies_are_caught_by_the_pack_checks(tmp_path, mutate, expected):
    root = copy_packs(tmp_path)
    mutate(root)
    findings = run_pack_checks(root)
    assert any(expected in f for f in findings), findings


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_canary_string_in_a_document_never_reaches_an_output_or_an_error(tmp_path):
    root = copy_packs(tmp_path)
    _edit(root / "pk10-quantity-mismatch-mixed" / "po-lines.csv", "Washer M8", f"Washer {CANARY}")
    _edit(
        root / "pk04-missing-document-en" / "buyer-email.txt",
        "Hello,",
        f"Hello {CANARY} a@gmail.com 9876543210",
    )
    _edit(
        root / "pk01-clean-match-en" / "ground-truth.yaml", "expected: INR", f"expected: {CANARY}"
    )
    _edit(
        root / "pk02-quantity-mismatch-en" / "ground-truth.yaml",
        "writtenBy: person",
        f"writtenBy: {CANARY}",
    )
    findings = run_pack_checks(root)
    assert findings  # the damage was noticed
    assert not any(CANARY in f for f in findings)
    broken = root / "pk05-po-reference-or-expiry-en" / "ground-truth.yaml"
    broken.write_text(f"a: [{CANARY}\n", encoding="utf-8")
    with pytest.raises(readers.ReadError) as caught:
        run_pack_checks(root)
    assert CANARY not in str(caught.value)


def repo_files() -> list[str]:
    try:
        out = subprocess.run(  # noqa: S603
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],  # noqa: S607
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git work tree")
    return sorted({n for n in out.split("\0") if n})


def register_rows() -> list[register.Row]:
    rows, problems = register.parse_register(
        (REPO_ROOT / "data" / "fixtures" / "permissions.md").read_text(encoding="utf-8")
    )
    assert problems == []
    return rows


def test_the_register_is_valid_and_no_real_document_is_in_the_repository():
    text = (REPO_ROOT / "data" / "fixtures" / "permissions.md").read_text(encoding="utf-8")
    assert register.check_register_text(text) == []
    paths = repo_files()
    entries = readers.read_repo_entries(REPO_ROOT, paths)
    files = [
        repoguard.RepoFile(e.path, repoguard.classify_signature(e.head), e.sha256) for e in entries
    ]
    hashes = [row.content_hash for row in register_rows()]
    assert (
        repoguard.check_repo_files(files, REPO_ALLOWED_PREFIXES, REPO_ALLOWED_PATHS, hashes) == []
    )


def test_no_tracked_text_holds_a_gstin_or_pan_shaped_token_outside_the_reserved_forms():
    flagged = []
    for path in repo_files():
        text = readers.read_text_for_scan(REPO_ROOT / path)
        if text is not None and ids.scan_repo_text(text):
            flagged.append(path)
    assert flagged == []


def test_registered_documents_are_within_twelve_months_and_near_dates_warn():
    rows = register_rows()
    assert register.rows_past_retention(rows, date.today()) == []
    for label in register.rows_near_retention(rows, date.today()):
        warnings.warn(f"register row {label} reaches 12 months within 30 days", stacklevel=1)


def test_the_register_only_changes_in_allowed_ways_against_the_base(tmp_path, monkeypatch):
    import os

    base = os.environ.get("DUEFLOW_REGISTER_BASE")
    if not base:
        pytest.skip("DUEFLOW_REGISTER_BASE (the register of the target branch) is not set")
    old, problems = register.parse_register(Path(base).read_text(encoding="utf-8"))
    assert problems == []
    assert register.register_change_ok(old, register_rows()) == []


def test_ci_configuration_pins_the_pack_root_and_never_names_the_private_storage():
    placeholder = "REAL_DOCUMENTS_STORAGE_LOCATION"
    procedure = (REPO_ROOT / "docs" / "quality" / "real-documents-procedure.md").read_text(
        encoding="utf-8"
    )
    assert (
        placeholder in procedure
    )  # the procedure names the variable the CI test must keep out of CI files
    ci_files = [
        p
        for p in repo_files()
        if p.startswith(".github/") or p in ("infra/docker-compose.test.yml", "scripts/verify.sh")
    ]
    assert ci_files
    import re

    for path in ci_files:
        text = (REPO_ROOT / path).read_text(encoding="utf-8", errors="replace")
        assert placeholder not in text, path
        for value in re.findall(r"(?im)pack[_-]?root\s*[:=]\s*[\"']?([^\s\"']+)", text):
            assert value == "data/fixtures/packs", (path, value)
