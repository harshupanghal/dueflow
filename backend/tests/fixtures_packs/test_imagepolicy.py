"""NFR2.4: image signature and trailing-data rules (written before the module). Files are built here."""

import io
import struct
import zlib

import pytest
from PIL import Image

from fixture_checks import imagepolicy


def chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def tiny_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), (255, 255, 255)).save(buffer, "PNG")
    return buffer.getvalue()


def tiny_jpeg() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8), (255, 255, 255)).save(buffer, "JPEG")
    return buffer.getvalue()


def test_real_png_and_jpeg_files_are_accepted():
    assert imagepolicy.check_image(".png", tiny_png()) == []
    assert imagepolicy.check_image(".jpg", tiny_jpeg()) == []
    assert imagepolicy.check_image(".JPEG", tiny_jpeg()) == []


def test_extension_must_be_supported_and_match_the_signature():
    assert imagepolicy.check_image(".gif", tiny_png()) == ["unsupported image extension"]
    assert imagepolicy.check_image(".jpg", tiny_png()) == [
        "file signature does not match the extension"
    ]
    assert imagepolicy.check_image(".png", tiny_jpeg()) == [
        "file signature does not match the extension"
    ]
    assert imagepolicy.check_image(".png", b"") == ["file signature does not match the extension"]
    assert imagepolicy.check_image(".png", b"%PDF-1.4 renamed") == [
        "file signature does not match the extension"
    ]


def test_png_with_bytes_after_the_end_chunk_is_refused():
    findings = imagepolicy.check_image(".png", tiny_png() + b"%PDF-1.4\n%%EOF")
    assert findings == ["bytes follow the PNG end chunk"]
    assert imagepolicy.check_image(".png", tiny_png() + b"\n") == ["bytes follow the PNG end chunk"]


def test_png_without_an_end_chunk_or_with_a_cut_chunk_is_refused():
    signature = tiny_png()[:8]
    no_end = signature + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    assert imagepolicy.check_image(".png", no_end) == ["PNG has no end chunk"]
    cut = tiny_png()[:-6]
    assert imagepolicy.check_image(".png", cut) == ["PNG chunk structure is broken"]
    assert imagepolicy.check_image(".png", signature + b"\x00\x00") == [
        "PNG chunk structure is broken"
    ]
    overshoot = (
        signature + struct.pack(">I", 10**6) + b"IDAT" + b"\x00" * 8
    )  # a chunk longer than the file
    assert imagepolicy.check_image(".png", overshoot) == ["PNG chunk structure is broken"]


def test_jpeg_with_bytes_after_the_end_marker_is_refused():
    assert imagepolicy.check_image(".jpg", tiny_jpeg() + b"PK\x03\x04zip") == [
        "bytes follow the JPEG end marker"
    ]
    assert imagepolicy.check_image(".jpg", tiny_jpeg() + b"\x00") == [
        "bytes follow the JPEG end marker"
    ]


def test_jpeg_without_an_end_marker_or_with_a_broken_segment_is_refused():
    assert imagepolicy.check_image(".jpg", tiny_jpeg()[:-2]) == ["JPEG has no end marker"]
    assert imagepolicy.check_image(".jpg", b"\xff\xd8\xff\xe0\x00") == [
        "JPEG segment structure is broken"
    ]
    assert imagepolicy.check_image(".jpg", b"\xff\xd8\xff\xe0\xff\xff") == [
        "JPEG segment structure is broken"
    ]
    assert imagepolicy.check_image(".jpg", b"\xff\xd8\x00\x00") == [
        "JPEG segment structure is broken"
    ]
    assert imagepolicy.check_image(".jpg", b"\xff\xd8") == ["JPEG has no end marker"]
    assert imagepolicy.check_image(".jpg", b"\xff\xd8\xff") == [
        "JPEG segment structure is broken"
    ]  # cut marker
    assert (
        imagepolicy.check_image(".jpg", b"\xff\xd8\xff\xff\xd9") == []
    )  # a fill byte before the end marker


def test_an_end_marker_inside_a_segment_or_after_restart_markers_is_not_the_end():
    thumb = b"\xff\xe1\x00\x06\xff\xd9\x00\x00"  # APP1 segment whose body holds FF D9
    scan = (
        b"\xff\xda\x00\x04\x00\x00" + b"\x12\xff\x00\x34\xff\xd0\x56\xff\xff\xd9"
    )  # stuffing, RSTn, fill byte
    data = b"\xff\xd8" + thumb + scan
    assert imagepolicy.check_image(".jpg", data) == []
    assert imagepolicy.check_image(".jpg", data + b"x") == ["bytes follow the JPEG end marker"]
    standalone = b"\xff\xd8\xff\x01\xff\xd9"
    assert imagepolicy.check_image(".jpg", standalone) == []


@pytest.mark.parametrize("extension", [".png", ".jpg", ".jpeg"])
def test_findings_are_names_only(extension):
    for finding in imagepolicy.check_image(extension, b"CANARY not an image"):
        assert "CANARY" not in finding
