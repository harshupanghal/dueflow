"""Read every case with its documents, read values and exceptions, and check them together.

Read-only, with a fixed number of queries. All cases are checked against each other before a period
is applied, so a number used twice is found whichever months the two cases fall in. A value AI read
and nobody confirmed is compared but marked; amounts are given only once a person confirmed them.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.compliance.case_checks import DOCUMENT_TYPES, CaseRecord, Finding, check_cases, unread
from app.exceptions.service import latest_exceptions
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.models import (
    Buyer,
    Case,
    CaseDocumentChoice,
    CaseException,
    ConfirmedValue,
    Document,
)
from app.rules.dates import parse_date
from app.values.readiness import CONFIRMED_STATUSES

AMOUNTS = ("invoice.taxableTotal", "invoice.taxTotal", "invoice.invoiceTotal")


@dataclass(frozen=True)
class Period:
    """Invoice dates from the first to the last day, both included; ``None`` leaves a side open."""

    first: date | None = None
    last: date | None = None

    def holds(self, day: date | None) -> bool:
        """A case without an invoice date is always kept: nobody can say that it is outside."""
        if day is None:
            return True
        return (self.first is None or day >= self.first) and (self.last is None or day <= self.last)


@dataclass(frozen=True)
class CaseFile:
    case: Case
    buyer_name: str
    documents: list[Document]
    values: dict[str, ConfirmedValue]
    findings: list[Finding]
    unread: list[str]
    exceptions: list[CaseException]  # of the last check run, open ones first

    @property
    def invoice_date(self) -> date | None:
        value = self.values.get("invoice.invoiceDate")
        return parse_date(value.current_value or "") if value else None

    @property
    def open_exceptions(self) -> list[CaseException]:
        return [e for e in self.exceptions if e.status != "resolved"]

    def amount(self, key: str) -> str | None:
        """An amount a person confirmed."""
        value = self.values.get(key)
        return value.current_value if value and value.status in CONFIRMED_STATUSES else None

    def unconfirmed(self, finding: Finding) -> bool:
        """The finding rests on a value AI read and nobody confirmed."""
        return any(
            key in self.values and self.values[key].status not in CONFIRMED_STATUSES
            for key in finding.subject.split()
        )


@dataclass(frozen=True)
class CaseFiles:
    required: list[str]
    chosen: bool  # a person chose ``required``
    files: list[CaseFile]  # newest first, in the period
    case_numbers: dict[str, str]  # of every case


def required_documents(session: Session, ctx: WorkspaceContext) -> tuple[list[str], bool]:
    choice = session.get(CaseDocumentChoice, ctx.workspace_id)
    if choice is None:
        return list(DOCUMENT_TYPES), False
    return [t for t in DOCUMENT_TYPES if t in choice.document_types], True


def _record(
    case: Case, documents: Collection[Document], values: dict[str, ConfirmedValue]
) -> CaseRecord:
    return CaseRecord(
        case.case_id,
        case.po_reference,
        case.invoice_number,
        {d.document_type: d.content_hash for d in documents},
        {key: v.current_value for key, v in values.items()},
    )


def case_files(session: Session, ctx: WorkspaceContext, period: Period) -> CaseFiles:
    rows = session.execute(
        select(Case, Buyer.name)
        .join(Buyer, Buyer.buyer_id == Case.buyer_id)
        .where(Case.workspace_id == ctx.workspace_id, Case.deletion_status == "none")
        .order_by(Case.created_at.desc(), Case.case_id)
    ).all()
    documents: dict[str, list[Document]] = defaultdict(list)
    for document in scoped(session, ctx, Document, "document_id").list(
        order_by=(Document.uploaded_at, Document.document_id)
    ):
        documents[document.case_id].append(document)
    values: dict[str, dict[str, ConfirmedValue]] = defaultdict(dict)
    for value in scoped(session, ctx, ConfirmedValue, "confirmed_value_id").list(
        ConfirmedValue.field_key.not_like("%.line.%")
    ):
        values[value.case_id][value.field_key] = value
    exceptions = latest_exceptions(session, ctx)
    required, chosen = required_documents(session, ctx)
    records = {
        case.case_id: _record(case, documents[case.case_id], values[case.case_id])
        for case, _ in rows
    }
    findings = check_cases(list(records.values()), required)
    files = [
        CaseFile(
            case,
            buyer_name,
            documents[case.case_id],
            values[case.case_id],
            findings[case.case_id],
            unread(records[case.case_id]),
            sorted(exceptions.get(case.case_id, []), key=lambda e: e.status == "resolved"),
        )
        for case, buyer_name in rows
    ]
    return CaseFiles(
        required,
        chosen,
        [f for f in files if period.holds(f.invoice_date)],
        {case.case_id: case.case_number for case, _ in rows},
    )
