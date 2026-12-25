"""What is missing or does not agree in the documents of a case (pure, no I/O).

It compares what people confirmed on the documents with each other and across cases, and says which
two things differ. It never says what a law, a tax rule or a buyer requires: which documents a case
should hold is chosen by the workspace.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from app.rules.dates import parse_date

DOCUMENT_TYPES = ("po", "invoice", "delivery-evidence", "buyer-receipt")


@dataclass(frozen=True)
class CaseRecord:
    case_id: str
    po_reference: str  # typed when the case was opened
    invoice_number: str | None  # typed on the case
    documents: Mapping[str, str]  # document type -> content hash
    values: Mapping[str, str | None]  # confirmed values by field key


@dataclass(frozen=True)
class Finding:
    kind: (
        str  # missing-document | reference-differs | date-order | invoice-number-reused | same-file
    )
    subject: str  # a document type, or the field keys compared
    left: str | None = None
    right: str | None = None
    other_case_id: str | None = None


# what was typed on the case, then where the same number is read on a document
_REFERENCES = (
    ("po_reference", "po.poReference"),
    ("po_reference", "invoice.poReference"),
    ("invoice_number", "invoice.invoiceNumber"),
)
# the earlier step, then the later one
_DATE_ORDER = (
    ("po.poDate", "invoice.invoiceDate"),
    ("po.poDate", "delivery.deliveryDate"),
    ("delivery.deliveryDate", "receipt.receiptDate"),
)
_DOCUMENT_OF = {
    "po": "po",
    "invoice": "invoice",
    "delivery": "delivery-evidence",
    "receipt": "buyer-receipt",
}
_READ_KEYS = tuple(
    dict.fromkeys([key for _, key in _REFERENCES] + [key for pair in _DATE_ORDER for key in pair])
)


def reference_key(text: str) -> str:
    """Two spellings of one number: letter case and spaces do not matter, anything else does."""
    return "".join(text.split()).casefold()


def financial_year(day: date) -> int:
    """The year an April-to-March year starts in; many invoice series start again with it."""
    return day.year if day.month >= 4 else day.year - 1


def _day(case: CaseRecord, key: str) -> date | None:
    return parse_date(case.values.get(key) or "")


def _case_findings(case: CaseRecord, required: Collection[str]) -> list[Finding]:
    found = [
        Finding("missing-document", kind)
        for kind in DOCUMENT_TYPES
        if kind in required and kind not in case.documents
    ]
    for field, key in _REFERENCES:
        typed, read = getattr(case, field), case.values.get(key)
        if typed and read and reference_key(typed) != reference_key(read):
            found.append(Finding("reference-differs", key, typed, read))
    for earlier, later in _DATE_ORDER:
        first, second = _day(case, earlier), _day(case, later)
        if first and second and second < first:
            subject = f"{earlier} {later}"
            found.append(Finding("date-order", subject, first.isoformat(), second.isoformat()))
    return found


def _invoice_number(case: CaseRecord) -> str | None:
    return case.values.get("invoice.invoiceNumber") or case.invoice_number


def _may_restart(one: CaseRecord, other: CaseRecord) -> bool:
    """Both invoices are dated, in different April-to-March years."""
    first, second = _day(one, "invoice.invoiceDate"), _day(other, "invoice.invoiceDate")
    return bool(first and second and financial_year(first) != financial_year(second))


def _shared_findings(cases: Sequence[CaseRecord]) -> dict[str, list[Finding]]:
    numbers: dict[str, list[CaseRecord]] = defaultdict(list)
    files: dict[str, list[tuple[CaseRecord, str]]] = defaultdict(list)
    for case in cases:
        if number := _invoice_number(case):
            numbers[reference_key(number)].append(case)
        for kind in DOCUMENT_TYPES:
            if content := case.documents.get(kind):
                files[content].append((case, kind))
    found: dict[str, list[Finding]] = defaultdict(list)
    for same in numbers.values():
        for case in same:
            for other in same:
                if other is not case and not _may_restart(case, other):
                    found[case.case_id].append(
                        Finding(
                            "invoice-number-reused", "invoice.invoiceNumber",
                            _invoice_number(case), _invoice_number(other), other.case_id,
                        )
                    )  # fmt: skip
    for held in files.values():
        for case, kind in held:
            for other, _ in held:
                # One purchase order is often invoiced in parts, so the same order file is normal.
                if other is not case and kind != "po":
                    found[case.case_id].append(
                        Finding("same-file", kind, other_case_id=other.case_id)
                    )
    return found


def check_cases(cases: Sequence[CaseRecord], required: Collection[str]) -> dict[str, list[Finding]]:
    """Findings by case id; a case without any has an empty list."""
    shared = _shared_findings(cases)
    return {c.case_id: _case_findings(c, required) + shared.get(c.case_id, []) for c in cases}


def unread(case: CaseRecord) -> list[str]:
    """Fields of documents the case holds that nobody confirmed, so nothing was compared with them."""
    return [
        key
        for key in _READ_KEYS
        if _DOCUMENT_OF[key.split(".")[0]] in case.documents and not case.values.get(key)
    ]
