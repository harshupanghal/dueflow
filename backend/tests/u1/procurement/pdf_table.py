"""A supplier's quotation as a PDF: each text is drawn at its own place, as a word processor does."""

from __future__ import annotations

Placed = tuple[float, float, str]  # left, distance from the top, text
COLUMNS = (50, 90, 160, 330, 380, 430, 490)
TITLES = ("Sr", "Item code", "Description of goods", "Qty", "Unit", "Rate (INR)", "Amount")


def row(top: float, *cells: str) -> list[Placed]:
    return [(x, top, text) for x, text in zip(COLUMNS, cells, strict=False) if text]


def pdf_of(*pages: list[Placed]) -> bytes:
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for number, placed in enumerate(pages):
        drawn = "\n".join(
            f"BT /F1 10 Tf {x} {792 - top} Td ({text}) Tj ET" for x, top, text in placed
        ).encode("latin-1")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * number} 0 R "
            "/Resources << /Font << /F1 3 0 R >> >> >>".encode()
        )
        objects.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(drawn), drawn))
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    return bytes(out + b"startxref\n%d\n%%%%EOF\n" % start)


QUOTATION = [
    (50, 60, "Steel Mart, Pune"),
    (50, 80, "Quotation Q-77 dated 1 December 2026"),
    *row(120, *TITLES),
    *row(140, "1", "MS-10", "MS rod 10 mm", "1,250.5", "kg", "62.00", "77,531.00"),
    *row(153, "", "", "bright, IS 2062"),
    *row(173, "2", "BOLT", "Bolt M8", "1000", "Nos.", "4.50", "4,500.00"),
    *row(193, "", "", "", "", "", "Total", "82,031.00"),
    (50, 240, "Payment within 30 days. Rate valid for 15 days."),
]
