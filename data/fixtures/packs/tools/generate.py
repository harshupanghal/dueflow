"""Generate the golden set: 10 invented invoice packs, their ground truth and INDEX.yaml.

    backend/.venv/bin/python data/fixtures/packs/tools/generate.py --out data/fixtures/packs

Deterministic: fixed PDF creation date and metadata, fixed seeds for scan skew and speckle noise, one
committed font whose SHA-256 is checked first. Writes only inside the folder given with ``--out``. Reads
no network and runs no process. Prints pack ids and counts only.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import emit
import layout
import render_image
import render_pdf
from packdefs import PACKS, Doc, Pack

from fixture_checks import packset, readers, review

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE.parents[1] / "fonts"
FONT_FILE = "NotoSansDevanagari-Regular.ttf"
INDEX_VERSION = 1


class Writer:
    """Writes files below one root and refuses any path that leaves it."""

    def __init__(self, root: Path) -> None:
        root.mkdir(parents=True, exist_ok=True)
        self.root = root.resolve()

    def write(self, relative: str, data: bytes) -> None:
        target = (self.root / relative).resolve()
        if self.root not in target.parents:
            raise SystemExit("refusing to write outside the output folder")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def check_font() -> Path:
    font = FONT_DIR / FONT_FILE
    expected = (FONT_DIR / (FONT_FILE + ".sha256")).read_text(encoding="utf-8")
    if not review.font_hash_matches(readers.sha256_file(font), expected, FONT_FILE):
        raise SystemExit("refusing to run: the font file does not match its committed SHA-256")
    return font


def render_document(pack: Pack, doc: Doc, index: int, font: Path) -> bytes:
    lines = layout.document_lines(pack, doc)
    seed = pack.number * 100 + index
    if doc.fmt == "text-pdf":
        return render_pdf.render_text_pdf(lines, font)
    if doc.fmt == "scanned-pdf":
        return render_pdf.render_scanned_pdf(render_image.render_png(lines, font, seed))
    if doc.fmt == "image-png":
        stain = "GRN Number:" if "receipt.grnNumber" in pack.abstentions else None
        return render_image.render_png(lines, font, seed, stain)
    return ("\n".join(lines) + "\n").encode("utf-8")


def document_language(pack: Pack, doc: Doc) -> str:
    text = "\n".join(layout.document_lines(pack, doc))
    if packset.count_devanagari(text) == 0:
        return "english"
    return "hindi" if pack.language == "hindi" else "mixed"


def build_pack(pack: Pack, writer: Writer, font: Path) -> dict[str, Any]:
    documents: list[dict[str, Any]] = []
    for index, doc in enumerate(pack.docs):
        data = render_document(pack, doc, index, font)
        writer.write(f"{pack.pack_id}/{doc.name}", data)
        documents.append(
            {
                "documentId": doc.name,
                "documentType": emit.ROLE_TO_TYPE[doc.role],
                "format": doc.fmt,
                "pages": 1,
                "language": document_language(pack, doc),
                "contentHash": readers.sha256_bytes(data),
                "sizeBytes": len(data),
            }
        )
    truth = emit.dump_yaml(emit.ground_truth(pack))
    writer.write(f"{pack.pack_id}/ground-truth.yaml", truth)
    return {
        "packId": pack.pack_id,
        "scenario": pack.scenario,
        "language": pack.language,
        "reviewState": "review-pending",
        "documents": documents,
        "groundTruthHash": readers.sha256_bytes(truth),
    }


def generate(out: Path) -> list[str]:
    """Write every pack and INDEX.yaml into ``out``; return the pack ids."""
    font = check_font()
    writer = Writer(out)
    entries = [build_pack(pack, writer, font) for pack in PACKS]
    writer.write("INDEX.yaml", emit.dump_yaml({"indexVersion": INDEX_VERSION, "packs": entries}))
    return [entry["packId"] for entry in entries]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the golden-set packs.")
    parser.add_argument(
        "--out", required=True, type=Path, help="folder that receives the packs and INDEX.yaml"
    )
    args = parser.parse_args(argv)
    pack_ids = generate(args.out)
    print(f"generated {len(pack_ids)} packs into {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
