"""Tiny PDFs built byte by byte for the tests, including booby-trapped ones. Never committed as files."""

from __future__ import annotations


def build_pdf(
    catalog_extra: str = "", page_extra: str = "", extra_objects: tuple[str, ...] = ()
) -> bytes:
    """A one-page PDF; objects 5 and up are ``extra_objects`` so extras can be referenced as ``5 0 R``."""
    bodies = [
        f"<< /Type /Catalog /Pages 2 0 R {catalog_extra} >>".encode(),
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] /Contents 4 0 R {page_extra} >>".encode(),
        b"<< /Length 0 >>\nstream\n\nendstream",
        *[body.encode() for body in extra_objects],
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(bodies, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(bodies) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(bodies) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return bytes(out)
