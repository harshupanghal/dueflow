"""NFR3.2: the repository guard decides from signatures, names and hashes (written before the module)."""

import pytest

from fixture_checks import repoguard

PLACES = ("data/fixtures/packs/", "data/fixtures/u1/", "data/fixtures/fonts/")
H = "a" * 64


def f(path, kind="other", digest=H):
    return repoguard.RepoFile(path, kind, digest)


def check(files, allowed_paths=frozenset(), register_hashes=()):
    return repoguard.check_repo_files(files, PLACES, allowed_paths, register_hashes)


@pytest.mark.parametrize(
    ("head", "kind"),
    [
        (b"%PDF-1.7\n", "pdf"),
        (b"\x89PNG\r\n\x1a\n\x00", "png"),
        (b"\xff\xd8\xff\xe0", "jpeg"),
        (b"II*\x00\x08", "tiff"),
        (b"MM\x00*\x00", "tiff"),
        (b"GIF89a", "gif"),
        (b"GIF87a", "gif"),
        (b"PK\x03\x04rest", "zip"),
        (b"PK\x05\x06", "zip"),
        (b"plain text", "other"),
        (b"", "other"),
    ],
)
def test_content_signatures_are_recognised_by_their_first_bytes(head, kind):
    assert repoguard.classify_signature(head) == kind


def test_documents_inside_the_allowed_places_are_fine():
    files = [
        f("data/fixtures/packs/pk01-clean-match-en/po.pdf", "pdf"),
        f("data/fixtures/packs/pk03-price-mismatch-en/grn.png", "png"),
        f("data/fixtures/u1/po.pdf", "pdf"),
        f("data/fixtures/fonts/NotoSansDevanagari-Regular.ttf"),
        f("backend/app/main.py"),
    ]
    assert check(files) == []


def test_a_pdf_outside_the_allowed_places_is_caught_by_name_and_by_signature():
    findings = check([f("docs/context/invoice.pdf", "pdf")])
    assert findings == [
        "docs/context/invoice.pdf: document file name outside the allowed places",
        "docs/context/invoice.pdf: pdf content outside the allowed places",
    ]


def test_a_renamed_document_is_caught_by_its_signature_not_its_name():
    assert check([f("notes/scan.dat", "pdf")]) == [
        "notes/scan.dat: pdf content outside the allowed places"
    ]
    assert check([f("notes/readme.txt", "png")]) == [
        "notes/readme.txt: png content outside the allowed places"
    ]
    assert check([f("notes/data.bin", "zip")]) == [
        "notes/data.bin: zip content outside the allowed places"
    ]


def test_office_and_image_names_are_documents_by_extension():
    for name in (
        "a.docx",
        "a.XLSX",
        "a.pptx",
        "a.doc",
        "a.jpg",
        "a.JPEG",
        "a.tif",
        "a.gif",
        "a.png",
        "a.pdf",
    ):
        assert check([f(f"somewhere/{name}")]) == [
            f"somewhere/{name}: document file name outside the allowed places"
        ]


def test_the_controller_allowlist_admits_named_files_only():
    files = [f("docs/context/source/brief.docx", "zip")]
    assert check(files, allowed_paths=frozenset({"docs/context/source/brief.docx"})) == []
    other = [f("docs/context/source/other.docx", "zip")]
    assert len(check(other, allowed_paths=frozenset({"docs/context/source/brief.docx"}))) == 2


def test_a_file_equal_to_a_registered_hash_is_refused_anywhere():
    findings = check(
        [f("backend/notes.txt", digest=H), f("data/fixtures/packs/x/po.pdf", "pdf", digest=H)],
        (),
        register_hashes=[H],
    )
    assert findings == [
        "backend/notes.txt: content equals a registered real document",
        "data/fixtures/packs/x/po.pdf: content equals a registered real document",
    ]
    assert check([f("backend/notes.txt", digest="b" * 64)], register_hashes=[H]) == []


def test_a_path_prefix_must_match_whole_folders():
    assert check([f("data/fixtures/packs-evil/po.pdf", "pdf")]) != []
    assert check([f("xdata/fixtures/packs/po.pdf", "pdf")]) != []
