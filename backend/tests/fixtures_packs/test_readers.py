"""readers: reading, hashing and parsing on temporary folders; no decisions (written after the module)."""

import hashlib
import io

import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from fixture_checks import readers

DOCUMENT = """SYNTHETIC SAMPLE - NOT A REAL DOCUMENT
TAX INVOICE
Supplier: Acme Sample
Invoice Number: INV-2026-0001
Invoice Date: 2026-04-12
Currency: INR
Line | Description | Unit | Quantity | Unit Price | Line Total | Tax Rate | Tax Amount
L1 | Hex bolt | box | 100 | 125.50 | 12550.00 | 18 | 2259.00
L2 | हेक्स बोल्ट | pcs | 5 | 1.00 | 5.00 | 18 | 0.90
Taxable Total: 12555.00
Grand Total: 14814.90
Unlisted Label: ignored
"""


def test_hashing_and_reading_files(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes(b"hello")
    assert readers.sha256_file(path) == hashlib.sha256(b"hello").hexdigest()
    assert readers.sha256_bytes(b"hello") == readers.sha256_file(path)
    assert readers.read_bytes(path) == b"hello"
    assert readers.read_text(path) == "hello"
    with pytest.raises(readers.ReadError) as caught:
        readers.read_bytes(tmp_path / "missing-CANARY")
    assert "CANARY" not in str(caught.value)
    for call in (readers.sha256_file, readers.read_text):
        with pytest.raises(readers.ReadError):
            call(tmp_path / "missing")
    (tmp_path / "bad.bin").write_bytes(b"\xff\xfe\x00")
    with pytest.raises(readers.ReadError):
        readers.read_text(tmp_path / "bad.bin")


def test_yaml_is_loaded_safely_and_errors_are_plain(tmp_path):
    (tmp_path / "ok.yaml").write_text("a: [1, 2]\n", encoding="utf-8")
    assert readers.read_yaml(tmp_path / "ok.yaml") == {"a": [1, 2]}
    (tmp_path / "bad.yaml").write_text("a: [unclosed\n", encoding="utf-8")
    with pytest.raises(readers.ReadError):
        readers.read_yaml(tmp_path / "bad.yaml")
    (tmp_path / "evil.yaml").write_text(
        "!!python/object/apply:os.system ['echo x']\n", encoding="utf-8"
    )
    with pytest.raises(readers.ReadError):
        readers.read_yaml(tmp_path / "evil.yaml")


def test_listing_files_and_folders(tmp_path):
    (tmp_path / "b.txt").write_bytes(b"bb")
    (tmp_path / "a.txt").write_bytes(b"a")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "inner.txt").write_bytes(b"x")
    files = readers.list_files(tmp_path)
    assert [f.name for f in files] == ["a.txt", "b.txt"]
    assert files[1].size == 2 and files[0].sha256 == hashlib.sha256(b"a").hexdigest()
    assert readers.list_folders(tmp_path) == ["sub"]
    with pytest.raises(readers.ReadError):
        readers.list_files(tmp_path / "nope")
    with pytest.raises(readers.ReadError):
        readers.list_folders(tmp_path / "nope")


def test_repo_entries_give_head_and_hash_and_skip_missing_files(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "x.dat").write_bytes(b"%PDF-1.4 rest of the file")
    entries = readers.read_repo_entries(tmp_path, ["d/x.dat", "gone.txt", "d"], head_bytes=5)
    assert entries == [
        readers.RepoEntry(
            "d/x.dat", b"%PDF-", hashlib.sha256(b"%PDF-1.4 rest of the file").hexdigest()
        )
    ]


def test_text_for_scan_skips_binary_and_oversized_files(tmp_path):
    (tmp_path / "t.txt").write_text("plain text", encoding="utf-8")
    (tmp_path / "b.bin").write_bytes(b"abc\x00def")
    (tmp_path / "big.txt").write_bytes(b"x" * 100)
    assert readers.read_text_for_scan(tmp_path / "t.txt") == "plain text"
    assert readers.read_text_for_scan(tmp_path / "b.bin") is None
    assert readers.read_text_for_scan(tmp_path / "big.txt", limit=10) is None
    assert readers.read_text_for_scan(tmp_path / "missing") is None


def test_document_text_is_split_into_fields_and_lines():
    parsed = readers.parse_document_text(DOCUMENT)
    assert parsed["fields"] == {
        "invoiceNumber": "INV-2026-0001",
        "invoiceDate": "2026-04-12",
        "currency": "INR",
        "taxableTotal": "12555.00",
        "invoiceTotal": "14814.90",
    }
    assert len(parsed["lines"]) == 2
    assert parsed["lines"][1] == {
        "lineRef": "L2",
        "description": "हेक्स बोल्ट",
        "unit": "pcs",
        "quantity": "5",
        "unitPrice": "1.00",
        "lineTotal": "5.00",
        "taxRate": "18",
        "taxAmount": "0.90",
    }


def test_rows_before_a_header_and_extra_cells_are_tolerated():
    parsed = readers.parse_document_text(
        "L1 | a | b\nLine | Delivered Quantity\nL1 | 5 | surplus\n"
    )
    assert parsed["lines"] == [{}, {"lineRef": "L1", "deliveredQuantity": "5"}]


def test_printed_field_keys_follow_the_ground_truth_key_pattern():
    parsed = readers.parse_document_text(DOCUMENT)
    keys = readers.printed_field_keys("invoice", parsed)
    assert "invoice.invoiceNumber" in keys and "invoice.invoiceTotal" in keys
    assert "invoice.line.L1.quantity" in keys and "invoice.line.L2.description" in keys
    assert "invoice.line.L2.lineRef" in keys
    assert len(keys) == 5 + 16


def test_csv_text_is_read_after_the_marker_line():
    text = "SYNTHETIC SAMPLE - NOT A REAL DOCUMENT\nlineRef,quantity\nL1,50\nL2,55\n"
    assert readers.parse_csv_text(text) == [
        {"lineRef": "L1", "quantity": "50"},
        {"lineRef": "L2", "quantity": "55"},
    ]
    assert readers.parse_csv_text("only a marker") == []


def test_image_metadata_text_is_read_from_png_and_jpeg():
    png = io.BytesIO()
    info = PngInfo()
    info.add_text("Comment", "marker text")
    Image.new("RGB", (2, 2)).save(png, "PNG", pnginfo=info)
    assert readers.read_png_text(png.getvalue()) == "marker text"
    plain = io.BytesIO()
    Image.new("RGB", (2, 2)).save(plain, "PNG")
    assert readers.read_png_text(plain.getvalue()) is None
    jpeg = io.BytesIO()
    Image.new("RGB", (8, 8)).save(jpeg, "JPEG", comment=b"jpeg marker")
    assert readers.read_jpeg_comment(jpeg.getvalue()) == "jpeg marker"
    bare = io.BytesIO()
    Image.new("RGB", (8, 8)).save(bare, "JPEG")
    assert readers.read_jpeg_comment(bare.getvalue()) is None
    assert readers.read_jpeg_comment(b"\xff\xd8") is None  # no segments at all
