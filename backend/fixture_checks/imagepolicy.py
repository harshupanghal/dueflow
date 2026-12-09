"""Image rules for PNG and JPEG documents (NFR2.4). Pure: bytes in, findings out.

The signature must match the extension and no byte may follow the end chunk (PNG) or the end marker
(JPEG), so a file that is also another format, or carries an appended payload, is refused.
"""

from __future__ import annotations

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_JPEG_SOI = b"\xff\xd8"
_PNG_EXTENSIONS = frozenset({".png"})
_JPEG_EXTENSIONS = frozenset({".jpg", ".jpeg"})
_STANDALONE_MARKERS = frozenset({0x01, *range(0xD0, 0xD9)})


def _png_findings(data: bytes) -> list[str]:
    position = len(_PNG_SIGNATURE)
    while position + 8 <= len(data):
        length = int.from_bytes(data[position : position + 4], "big")
        kind = data[position + 4 : position + 8]
        end = position + 12 + length
        if end > len(data):
            return ["PNG chunk structure is broken"]
        if kind == b"IEND":
            return ["bytes follow the PNG end chunk"] if end != len(data) else []
        position = end
    if position == len(data):
        return ["PNG has no end chunk"]
    return ["PNG chunk structure is broken"]


def _skip_scan_data(data: bytes, position: int) -> int:
    """Move past entropy-coded data to the next real marker (or the end of the file)."""
    while position + 1 < len(data):
        if data[position] != 0xFF:
            position += 1
        elif data[position + 1] == 0x00 or 0xD0 <= data[position + 1] <= 0xD7:
            position += 2
        elif data[position + 1] == 0xFF:
            position += 1
        else:
            return position
    return len(data)


def _jpeg_findings(data: bytes) -> list[str]:
    position = 2
    while position < len(data):
        if data[position] != 0xFF:
            return ["JPEG segment structure is broken"]
        if position + 1 >= len(data):
            return ["JPEG segment structure is broken"]
        marker = data[position + 1]
        if marker == 0xFF:  # fill byte
            position += 1
        elif marker == 0xD9:
            return ["bytes follow the JPEG end marker"] if position + 2 != len(data) else []
        elif marker in _STANDALONE_MARKERS:
            position += 2
        else:
            if position + 4 > len(data):
                return ["JPEG segment structure is broken"]
            end = position + 2 + int.from_bytes(data[position + 2 : position + 4], "big")
            if end > len(data):
                return ["JPEG segment structure is broken"]
            position = _skip_scan_data(data, end) if marker == 0xDA else end
    return ["JPEG has no end marker"]


def check_image(extension: str, data: bytes) -> list[str]:
    """Findings for one image file given its extension (with the dot) and its bytes."""
    ext = extension.lower()
    if ext in _PNG_EXTENSIONS:
        return (
            _png_findings(data)
            if data.startswith(_PNG_SIGNATURE)
            else ["file signature does not match the extension"]
        )
    if ext in _JPEG_EXTENSIONS:
        if not data.startswith(_JPEG_SOI):
            return ["file signature does not match the extension"]
        return _jpeg_findings(data)
    return ["unsupported image extension"]
