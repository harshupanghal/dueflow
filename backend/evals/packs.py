"""Loads a fixture pack's index row and its ``ground-truth.yaml`` (FR14.1, FR14.3). Reads only.

Harness uploads come from the document list only, never from the ground truth
(``data/fixtures/packs/README.md``).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_PACKS_DIR = Path(__file__).resolve().parents[2] / "data" / "fixtures" / "packs"

# INDEX.yaml's own documentType label -> the app's upload document_type. "lines-csv" repeats the
# pack's PO lines in a different format (data/fixtures/packs/README.md), so it uploads as "po" and
# may be refused as a duplicate of po.pdf; that refusal is expected, not a harness failure.
_UPLOAD_TYPE = {"lines-csv": "po"}

_MIME_OF = {
    "text-pdf": "application/pdf",
    "scanned-pdf": "application/pdf",
    "image-png": "image/png",
    "image-jpeg": "image/jpeg",
    "csv": "text/csv",
    "text": "text/plain",
}


def upload_type(label: str) -> str:
    return _UPLOAD_TYPE.get(label, label)


def mime_of(fmt: str) -> str:
    return _MIME_OF[fmt]


@dataclass(frozen=True)
class PackDocument:
    document_id: str
    document_type: str  # the index's own label; see upload_type()
    format: str


@dataclass(frozen=True)
class ExpectedValue:
    field_key: str
    expected: str


@dataclass(frozen=True)
class ExpectedException:
    rule_id: str
    outcome: str
    line_ref: str | None


@dataclass(frozen=True)
class GroundTruth:
    values: tuple[ExpectedValue, ...]
    expected_exceptions: tuple[ExpectedException, ...]
    abstention_expected: tuple[str, ...]


@dataclass(frozen=True)
class Pack:
    pack_id: str
    scenario: str
    language: str
    folder: Path
    documents: tuple[PackDocument, ...]
    ground_truth: GroundTruth


def _ground_truth(folder: Path) -> GroundTruth:
    raw = yaml.safe_load((folder / "ground-truth.yaml").read_text(encoding="utf-8"))
    return GroundTruth(
        values=tuple(ExpectedValue(v["fieldKey"], v["expected"]) for v in raw["values"]),
        expected_exceptions=tuple(
            ExpectedException(e["ruleId"], e["outcome"], e.get("lineRef"))
            for e in raw["expectedExceptions"]
        ),
        abstention_expected=tuple(raw["abstentionExpected"]),
    )


def load_packs(packs_dir: Path = DEFAULT_PACKS_DIR) -> list[Pack]:
    """Every live (non-``retired``) pack in ``packs_dir``'s ``INDEX.yaml``, in index order."""
    index = yaml.safe_load((packs_dir / "INDEX.yaml").read_text(encoding="utf-8"))
    packs: list[Pack] = []
    for row in index["packs"]:
        if row["reviewState"] == "retired":
            continue
        folder = packs_dir / row["packId"]
        packs.append(
            Pack(
                pack_id=row["packId"],
                scenario=row["scenario"],
                language=row["language"],
                folder=folder,
                documents=tuple(
                    PackDocument(d["documentId"], d["documentType"], d["format"])
                    for d in row["documents"]
                ),
                ground_truth=_ground_truth(folder),
            )
        )
    return packs
