"""Where each word stands on the pages of a PDF, PNG or JPEG, read on this machine.

Poppler gives the words of a PDF; a page without any is a scan and is read by Tesseract. Both print
the same table of words. Nothing is sent anywhere, and the text is never logged.
"""

from __future__ import annotations

import tempfile
from collections import defaultdict
from pathlib import Path

from app.documents.word_table import Word
from app.extraction import page_text
from app.platform.job_types import JobFailure

SURE = 60  # Tesseract's own confidence, out of 100; Poppler reads the text itself and says 100


def _words(table: str) -> dict[int, list[Word]]:
    """Words by page. A row that is not a word (a page, a block, a line) has no text of its own."""
    pages: dict[int, list[Word]] = defaultdict(list)
    for row in table.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) != 12 or cells[0] != "5" or not cells[11].strip():
            continue
        left, top, width, height, sure = (float(c) for c in cells[6:11])
        pages[int(cells[1])].append(
            Word(cells[11].strip(), left, top, width, height, sure=sure >= SURE)
        )
    return pages


def _scan(image: bytes) -> list[Word]:
    return _words(page_text.ocr_image(image, "tsv")).get(1, [])


def page_words(
    data: bytes, mime_type: str, page_count: int, max_scans: int
) -> tuple[list[list[Word]], list[int]]:
    """The words of every page, and the numbers of the pages that were scans."""
    if mime_type.startswith("image/"):
        return [_scan(data)], [1]
    with tempfile.TemporaryDirectory() as folder:  # the copy is removed right after
        pdf = Path(folder) / "file.pdf"
        pdf.write_bytes(data)
        done = page_text.run_program(["pdftotext", "-tsv", str(pdf), "-"])
        if done.returncode != 0:
            raise JobFailure("document_unreadable")
        found = _words(done.stdout.decode("utf-8", errors="replace"))
        scans = [n for n in range(1, page_count + 1) if not found.get(n)]
        if len(scans) > max_scans:
            raise JobFailure("document_unreadable")
        for number in scans:
            found[number] = _scan(page_text.render_page(pdf, number))
    return [found[n] for n in range(1, page_count + 1)], scans
