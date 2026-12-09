"""Text PDF and image-only PDF renderers (NFR9.2: fixed dates and metadata, fixed font).

Latin text uses the built-in Helvetica of the PDF format; Devanagari runs use the committed Noto Sans
Devanagari file (the font has no Latin letters) shaped by HarfBuzz so that letter clusters are correct.
The synthetic marker is on the page as text and is also the PDF /Subject.
"""

from __future__ import annotations

import io
import re
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF

from fixture_checks.identifiers import MARKER

CREATED = datetime(2026, 1, 1, tzinfo=UTC)
_DEVANAGARI = re.compile(r"[ऀ-ॿ‌‍]+(?:[ ]+[ऀ-ॿ‌‍]+)*")


def split_runs(text: str) -> list[tuple[bool, str]]:
    """Split a line into (is_devanagari, text) runs; spaces between Devanagari words stay in the run."""
    runs: list[tuple[bool, str]] = []
    position = 0
    for match in _DEVANAGARI.finditer(text):
        if match.start() > position:
            runs.append((False, text[position : match.start()]))
        runs.append((True, match.group()))
        position = match.end()
    if position < len(text):
        runs.append((False, text[position:]))
    return runs


def _new_pdf() -> FPDF:
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_creation_date(CREATED)
    pdf.set_title("Synthetic sample document")
    pdf.set_subject(MARKER)
    pdf.set_author("DueFlow fixture generator")
    pdf.set_creator("DueFlow fixture generator")
    pdf.set_compression(True)
    return pdf


_OPEN_ACTION = re.compile(rb"/OpenAction \[[^\]]*\]")


def _drop_open_action(data: bytes) -> bytes:
    """fpdf2 always writes a harmless ``/OpenAction`` page destination in the catalog. The PDF policy refuses
    any catalog ``/OpenAction``, so it is blanked with spaces of the same length (offsets stay valid)."""
    return _OPEN_ACTION.sub(lambda match: b" " * len(match.group()), data, count=1)


def render_text_pdf(lines: Sequence[str], font_path: Path) -> bytes:
    """One A4 page; the first and last lines are the marker, the second is the title."""
    pdf = _new_pdf()
    pdf.add_font("NotoDevanagari", "", str(font_path))
    pdf.set_text_shaping(True)
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(False)
    pdf.add_page()
    for index, line in enumerate(lines):
        title = index == 1
        for is_devanagari, run in split_runs(line):
            if is_devanagari:
                pdf.set_font("NotoDevanagari", size=10)
            else:
                pdf.set_font("Helvetica", style="B" if title else "", size=14 if title else 10)
            pdf.write(6, run)
        pdf.ln(7 if title else 6)
    return _drop_open_action(bytes(pdf.output()))


def render_scanned_pdf(page_png: bytes) -> bytes:
    """An image-only PDF (no text layer) holding one raster page."""
    pdf = _new_pdf()
    pdf.set_auto_page_break(False)
    pdf.add_page()
    pdf.image(io.BytesIO(page_png), x=0, y=0, w=210, h=297)
    return _drop_open_action(bytes(pdf.output()))
