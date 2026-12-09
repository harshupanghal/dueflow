"""The pack-check pipeline used by the whole-pack tests: it calls the pure checks over a packs folder.

It prints nothing and returns findings only: pack ids, document names, rule wording and counts, never
text taken from a document (NFR12.1). The generator's pack definitions are the source of the text of
scanned and image documents (they have no text layer), as the functional spec says.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import Any

from fixture_checks import (
    dates,
    groundtruth,
    identifiers,
    imagepolicy,
    money,
    packset,
    pdfpolicy,
    pdfreader,
    readers,
    review,
    uploads,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKS_ROOT = REPO_ROOT / "data" / "fixtures" / "packs"
TOOLS_DIR = PACKS_ROOT / "tools"
NOT_PACK_FOLDERS = frozenset({"tools"})
ROLE_FOR_TYPE = {
    "po": "po",
    "invoice": "invoice",
    "delivery-evidence": "delivery",
    "buyer-receipt": "receipt",
    "buyer-email": "email",
    "lines-csv": "csv",
}


def load_tool(name: str) -> Any:
    """Import a generator module (the tools folder is not a package)."""
    if str(TOOLS_DIR) not in sys.path:
        sys.path.insert(0, str(TOOLS_DIR))
    return importlib.import_module(name)


def _document_text(pack_def: Any, entry_doc: dict[str, Any], data: bytes) -> tuple[str, list[str]]:
    """The text of a document and the text of each page (a text PDF has a layer; others use the source)."""
    layout = load_tool("layout")
    fmt = entry_doc["format"]
    if fmt == "text-pdf":
        pages = pdfreader.read_pdf_pages_text(data)
        return "\n".join(pages), pages
    if fmt in ("scanned-pdf", "image-png", "image-jpeg"):
        doc = next(d for d in pack_def.docs if d.name == entry_doc["documentId"])
        text = "\n".join(layout.document_lines(pack_def, doc))
        return text, [text]
    text = data.decode("utf-8")
    return text, [text]


def _printed(role: str, parsed: dict[str, Any]) -> dict[str, str]:
    out = {f"{role}.{name}": value for name, value in parsed["fields"].items()}
    for line in parsed["lines"]:
        for name, value in line.items():
            if name:
                out[f"{role}.line.{line['lineRef']}.{name}"] = value
    return out


def run_pack_checks(root: Path) -> list[str]:  # noqa: C901 - one linear pipeline of checks
    packdefs = load_tool("packdefs")
    definitions = {p.pack_id: p for p in packdefs.PACKS}
    findings: list[str] = []
    index = readers.read_yaml(root / "INDEX.yaml")
    if not isinstance(index, dict) or not isinstance(index.get("packs"), list):
        return ["INDEX.yaml has no packs list"]
    infos: list[packset.PackInfo] = []
    for entry in index["packs"]:
        pack_id = entry["packId"]
        folder = root / pack_id
        who = pack_id
        files = {f.name: f for f in readers.list_files(folder)}
        findings += [f"{who}: {m}" for m in review.check_review_entry(entry)]
        current = review.pack_hash({name: f.sha256 for name, f in files.items()})
        if review.effective_state(entry, current) != entry["reviewState"]:
            findings.append(f"{who}: review is stale")
        findings += [
            f"{who}: {m}" for m in uploads.check_upload_list(entry, uploads.upload_list(entry))
        ]
        truth_info = files.get("ground-truth.yaml")
        if truth_info is None or truth_info.sha256 != entry["groundTruthHash"]:
            findings.append(f"{who}: ground-truth.yaml hash differs from the index")
        pack_def = definitions.get(pack_id)
        doc_infos: list[packset.DocInfo] = []
        parsed_docs: dict[str, tuple[str, dict[str, Any]]] = {}
        csv_rows: dict[str, list[dict[str, str]]] = {}
        for doc in entry["documents"]:
            name = doc["documentId"]
            on_disk = files.get(name)
            if on_disk is None:
                findings.append(f"{who}/{name}: listed but not on disk")
                continue
            if on_disk.sha256 != doc["contentHash"] or on_disk.size != doc["sizeBytes"]:
                findings.append(f"{who}/{name}: index hash or size differs from the file")
            data = readers.read_bytes(folder / name)
            text, pages = _document_text(pack_def, doc, data)
            fmt = doc["format"]
            role = ROLE_FOR_TYPE[doc["documentType"]]
            if fmt == "text-pdf":
                findings += [f"{who}/{name}: {m}" for m in identifiers.check_marker_pages(pages)]
                findings += [
                    f"{who}/{name}: {m}" for m in pdfpolicy.check_pdf(pdfreader.describe_pdf(data))
                ]
            elif fmt == "scanned-pdf":
                findings += [
                    f"{who}/{name}: {m}"
                    for m in identifiers.check_marker_metadata(pdfreader.read_pdf_subject(data))
                ]
                findings += [
                    f"{who}/{name}: {m}" for m in pdfpolicy.check_pdf(pdfreader.describe_pdf(data))
                ]
            elif fmt == "image-png":
                findings += [
                    f"{who}/{name}: {m}"
                    for m in identifiers.check_marker_metadata(readers.read_png_text(data))
                ]
                findings += [
                    f"{who}/{name}: {m}" for m in imagepolicy.check_image(Path(name).suffix, data)
                ]
            else:
                findings += [
                    f"{who}/{name}: {m}" for m in identifiers.check_marker_first_line(text)
                ]
            findings += [f"{who}/{name}: {m}" for m in identifiers.check_identifiers(text)]
            if len(pages) != doc["pages"]:
                findings.append(f"{who}/{name}: page count differs from the index")
            parsed_docs[name] = (role, readers.parse_document_text(text))
            doc_infos.append(
                packset.DocInfo(
                    name, fmt, on_disk.size, int(doc["pages"]), packset.count_devanagari(text)
                )
            )
            if fmt == "csv":
                csv_rows[name] = readers.parse_csv_text(text)
        infos.append(
            packset.PackInfo(
                pack_id,
                pack_id,
                entry["scenario"],
                entry["language"],
                entry["reviewState"],
                tuple(doc_infos),
                frozenset(files),
            )
        )
        truth = readers.read_yaml(folder / "ground-truth.yaml")
        pages_by_doc = {d["documentId"]: int(d["pages"]) for d in entry["documents"]}
        findings += [
            f"{who}: {m}"
            for m in groundtruth.check_ground_truth(
                truth,
                pack_id=pack_id,
                language=entry["language"],
                scenario=entry["scenario"],
                documents=pages_by_doc,
            )
        ]
        if not isinstance(truth, dict):
            continue
        printed: dict[str, str] = {}
        printed_by_doc: dict[str, dict[str, str]] = {}
        for name, (role, parsed) in parsed_docs.items():
            if role in ("po", "invoice", "delivery", "receipt"):
                printed_by_doc[name] = _printed(role, parsed)
                printed.update(printed_by_doc[name])
                if role in ("po", "invoice"):
                    findings += [
                        f"{who}/{name}: {m}"
                        for m in money.check_priced_document(parsed["lines"], parsed["fields"])
                    ]
        po_lines = next((p["lines"] for r, p in parsed_docs.values() if r == "po"), [])
        for name, rows in csv_rows.items():
            findings += [f"{who}/{name}: {m}" for m in _csv_findings(rows, po_lines)]
        findings += [f"{who}: {m}" for m in groundtruth.check_completeness(list(printed), truth)]
        for item in truth.get("values", []):
            shown = printed_by_doc.get(item["documentId"], {}).get(item["fieldKey"])
            if shown != item["expected"]:
                findings.append(
                    f"{who}: expected value differs from the printed value for {item['fieldKey']}"
                )
        date_values = _date_values(parsed_docs)
        allowed = pack_def.date_defects if pack_def is not None else frozenset()
        findings += [
            f"{who}: {m}"
            for m in dates.check_pack_dates(date_values, allowed, frozenset({"deliveryDate"}))
        ]
    findings += packset.check_pack_set(
        infos,
        list(definitions),
        [f for f in readers.list_folders(root) if f not in NOT_PACK_FOLDERS],
    )
    return findings


def _csv_findings(rows: list[dict[str, str]], po_lines: list[dict[str, str]]) -> list[str]:
    """CSV lines are exact (quantity x price = total) and repeat the PO lines."""
    findings: list[str] = []
    for number, row in enumerate(rows, start=1):
        try:
            total = money.line_total(
                money.parse_amount(row["quantity"]), money.parse_amount(row["unitPrice"])
            )
            if total != money.parse_amount(row["lineTotal"]):
                findings.append(f"row {number}: line total differs from quantity x unit price")
        except (money.MoneyError, KeyError):
            findings.append(f"row {number}: amounts are not plain decimals")
    keys = ("lineRef", "quantity", "unitPrice", "lineTotal")
    if [tuple(r.get(k) for k in keys) for r in rows] != [
        tuple(p.get(k) for k in keys) for p in po_lines
    ]:
        findings.append("csv lines differ from the PO lines")
    return findings


def _date_values(parsed_docs: dict[str, tuple[str, dict[str, Any]]]) -> dict[str, str]:
    values: dict[str, str] = {}
    for role, parsed in parsed_docs.values():
        fields = parsed["fields"]
        for name in ("poDate", "poValidTill", "invoiceDate", "deliveryDate"):
            if name in fields and (role, name) in {
                ("po", "poDate"),
                ("po", "poValidTill"),
                ("invoice", "invoiceDate"),
                ("delivery", "deliveryDate"),
            }:
                values[name] = fields[name]
    return values
