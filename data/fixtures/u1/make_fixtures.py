"""Builds the synthetic PDF fixtures for the walking skeleton (no real customer data).

Run ``python data/fixtures/u1/make_fixtures.py`` from the repository root to (re)write
``po.pdf`` and ``invoice.pdf``. The PDFs are written byte by byte, so no PDF library is
needed and the output is identical on every run. ``build_pdf`` is also used by the backend tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf(lines: list[str], pages: int = 1) -> bytes:
    """A valid PDF with ``pages`` pages; the text lines are drawn on the first page."""
    page_ids = [4 + 2 * i for i in range(pages)]
    stream_lines = ["BT", "/F1 12 Tf", "14 TL", "50 780 Td"]
    stream_lines += [f"({_escape(line)}) Tj T*" for line in lines]
    stream_lines.append("ET")
    stream = "\n".join(stream_lines).encode("latin-1")
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        ("<< /Type /Pages /Kids [" + " ".join(f"{p} 0 R" for p in page_ids) + f"] /Count {pages} >>").encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for index, page_id in enumerate(page_ids):
        content = stream if index == 0 else b"BT ET"
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {page_id + 1} 0 R "
            f"/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream")
    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    return bytes(out)


PO_LINES = [
    "PURCHASE ORDER",
    "PO number: PO-100",
    "Buyer: Globex Retail Ltd",
    "Line L1: Widget A4  Quantity: 100 units",
]
INVOICE_LINES = [
    "INVOICE",
    "Invoice number: INV-900",
    "PO reference: PO-100",
    "Line L1: Widget A4  Quantity: 120 units",
]


def main() -> int:
    (HERE / "po.pdf").write_bytes(build_pdf(PO_LINES))
    (HERE / "invoice.pdf").write_bytes(build_pdf(INVOICE_LINES))
    print(f"wrote {HERE / 'po.pdf'} and {HERE / 'invoice.pdf'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
