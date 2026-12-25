"""The exception pack: one ZIP an accountant can open without DueFlow.

It holds plain CSV lists (cases, what to look at, required records, files) and the original
documents of the cases that have something to look at. It states what the records say and which
things differ; it draws no tax or legal conclusion.
"""

from __future__ import annotations

import csv
import io
import tempfile
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import IO

from app.audit.recorder import record
from app.compliance.cases import AMOUNTS, CaseFile, CaseFiles, Period, case_files
from app.compliance.records import HeldRecord, held_records
from app.compliance.wording import DOCUMENTS, field_label, finding_text
from app.documents.store import DocumentStore, StoredFile, StoreError
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.models import Case, Document
from app.rules.dates import india_today

MAX_ORIGINALS_BYTES = 100 * 1024 * 1024
_IN_MEMORY = 5 * 1024 * 1024
_FORMULA = ("=", "+", "-", "@", "\t", "\r")
_STANDING = {
    "missing": "no copy",
    "expired": "expired",
    "not-started": "not valid yet",
    "unknown": "end date not recorded",
    "expiring": "expires soon",
    "valid": "valid",
}

Row = Sequence[object]


@dataclass(frozen=True)
class _Original:
    case_id: str
    case_number: str
    kind: str
    name: str
    document_id: str
    size: int
    stored: StoredFile

    @property
    def path(self) -> str:
        return f"documents/{self.case_number}/{self.kind} - {self.name}"


def _cell(value: object) -> str:
    """Text that a spreadsheet will not run as a formula."""
    text = "" if value is None else str(value)
    return f"'{text}" if text.startswith(_FORMULA) else text


def csv_bytes(header: Row, rows: Iterable[Row]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows([_cell(v) for v in row] for row in rows)
    return out.getvalue().encode("utf-8-sig")  # the mark makes Excel read it as UTF-8


def _cases_csv(files: Sequence[CaseFile], required: Sequence[str]) -> bytes:
    def row(f: CaseFile) -> Row:
        held = {d.document_type for d in f.documents}
        return [
            f.case.case_number, f.buyer_name, f.case.po_reference, f.case.invoice_number,
            f.invoice_date, *(f.amount(key) or "not confirmed" for key in AMOUNTS), f.case.state,
            "; ".join(name for kind, name in DOCUMENTS.items() if kind in held),
            "; ".join(DOCUMENTS[kind] for kind in required if kind not in held),
            len(f.findings), len(f.open_exceptions),
            "; ".join(field_label(key) for key in f.unread),
        ]  # fmt: skip

    header = [
        "Case", "Buyer", "PO number", "Invoice number", "Invoice date", "Taxable total",
        "Tax total", "Invoice total", "State", "Documents held", "Documents missing",
        "Document findings", "Open exceptions", "Not read, so not compared",
    ]  # fmt: skip
    return csv_bytes(header, map(row, files))


def _findings_csv(found: CaseFiles) -> bytes:
    rows: list[Row] = []
    for f in found.files:
        start = [f.case.case_number, f.buyer_name, f.case.invoice_number]
        for finding in f.findings:
            note = "Rests on a value nobody confirmed yet" if f.unconfirmed(finding) else ""
            text = finding_text(finding, found.case_numbers)
            rows.append([*start, "Documents", text, "", "open", "", note])
        for e in f.exceptions:
            compared = "; ".join(f"{name}: {value}" for name, value in e.compared_values.items())
            rows.append(
                [*start, "Invoice check", e.issue, compared, e.status, e.resolution_outcome,
                 e.resolution_note]
            )  # fmt: skip
    header = [
        "Case", "Buyer", "Invoice number", "Found by", "What", "Values compared", "Status",
        "Outcome", "Note",
    ]  # fmt: skip
    return csv_bytes(header, rows)


def _records_csv(records: Sequence[HeldRecord]) -> bytes:
    def row(held: HeldRecord) -> Row:
        newest = held.copies[0] if held.copies else None
        return [
            held.required.name, held.vendor_name or "own company", _STANDING[held.standing.status],
            held.standing.on, newest.number if newest else None,
            newest.valid_from if newest else None, newest.expires_on if newest else None,
            newest.original_name if newest else None,
        ]  # fmt: skip

    header = [
        "Record", "Of", "Standing", "Ends, ended or starts on", "Number on the newest copy",
        "Valid from", "Valid until", "File",
    ]  # fmt: skip
    return csv_bytes(header, map(row, records))


def _original(case: Case, document: Document) -> _Original:
    stored = StoredFile(document.storage_key, document.key_id, document.nonce)
    return _Original(
        case.case_id, case.case_number, document.document_type, document.original_name, document.document_id,
        document.size_bytes, stored,
    )  # fmt: skip


def _split(originals: Sequence[_Original]) -> tuple[list[_Original], list[_Original]]:
    """What fits in the pack, in order, and what does not."""
    packed: list[_Original] = []
    left: list[_Original] = []
    room = MAX_ORIGINALS_BYTES
    for original in originals:
        fits = original.size <= room
        (packed if fits else left).append(original)
        room -= original.size if fits else 0
    return packed, left


def _readme(period: Period, made_on: date, case_count: int, undated: int) -> str:
    first = period.first.isoformat() if period.first else "the beginning"
    last = period.last.isoformat() if period.last else "today"
    return "\r\n".join(
        [
            f"Exception pack made on {made_on.isoformat()}",
            f"Invoices dated from {first} to {last}: {case_count} cases, "
            f"{undated} of them without a known invoice date.",
            "",
            "cases.csv      every case in the period; amounts only when a person confirmed them",
            "findings.csv   what is missing or does not agree, and the outcome of each check",
            "records.csv    the records the company said it must hold, and until when they are valid",
            "files.csv      the original documents, and any that are not in this pack",
            "documents      the originals of each case that has something to look at",
            "",
            "The lists say what the documents and people in DueFlow say. They are not tax or legal",
            "advice, and a case without a finding is not thereby correct.",
            "",
        ]
    )


def build_pack(
    db: Database,
    store: DocumentStore,
    ctx: WorkspaceContext,
    period: Period,
    *,
    now: Clock = utc_now,
) -> IO[bytes]:
    """The ZIP, at its start, in a temporary file that is deleted when it is closed."""
    today = india_today(now())
    with db.begin() as session:
        found = case_files(session, ctx, period)
        originals = [
            _original(f.case, d)
            for f in found.files
            if f.findings or f.open_exceptions
            for d in f.documents
        ]
        packed, left = _split(originals)
        undated = sum(f.invoice_date is None for f in found.files)
        texts = {
            "README.txt": _readme(period, today, len(found.files), undated).encode(),
            "cases.csv": _cases_csv(found.files, found.required),
            "findings.csv": _findings_csv(found),
            "records.csv": _records_csv(held_records(session, ctx, today=today)),
        }
        record(session, ctx, "pack-downloaded", ref=("workspace", ctx.workspace_id), now=now)
        for original in packed:
            ref = ("document", original.document_id)
            record(session, ctx, "document-viewed", case_id=original.case_id, ref=ref, now=now)

    listed: list[Row] = [
        [o.case_number, DOCUMENTS[o.kind], o.name, "not in the pack: it would be too large"]
        for o in left
    ]
    out: IO[bytes] = tempfile.SpooledTemporaryFile(max_size=_IN_MEMORY)  # noqa: SIM115
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
        for name, content in texts.items():
            pack.writestr(name, content)
        for original in packed:
            try:
                data = store.get(ctx.workspace_id, original.document_id, original.stored)
            except StoreError:
                where = "not in the pack: the file could not be read"
            else:
                pack.writestr(original.path, data, zipfile.ZIP_STORED)
                where = original.path
            listed.append([original.case_number, DOCUMENTS[original.kind], original.name, where])
        header = ["Case", "Document", "File name", "Where"]
        pack.writestr("files.csv", csv_bytes(header, listed))
    out.seek(0)
    return out
