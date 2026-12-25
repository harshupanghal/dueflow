"""The compliance page: records in force, and cases whose documents are missing or do not agree."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.compliance.cases import CaseFile, Period, case_files
from app.compliance.records import HeldRecord, held_records
from app.compliance.wording import field_label, finding_text
from app.platform.context import WorkspaceContext


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _record_row(held: HeldRecord) -> dict[str, Any]:
    return {
        "requiredId": held.required.required_id,
        "name": held.required.name,
        "vendorName": held.vendor_name,
        "remindDays": held.required.remind_days,
        "status": held.standing.status,
        "on": _iso(held.standing.on),
        "days": held.standing.days,
        "copies": [
            {
                "copyId": c.copy_id,
                "fileName": c.original_name,
                "number": c.number,
                "validFrom": _iso(c.valid_from),
                "expiresOn": _iso(c.expires_on),
                "noExpiry": c.no_expiry,
                "addedAt": c.added_at.isoformat(),
            }
            for c in held.copies
        ],
    }


def _case_row(file: CaseFile, case_numbers: dict[str, str]) -> dict[str, Any]:
    return {
        "caseId": file.case.case_id,
        "caseNumber": file.case.case_number,
        "buyerName": file.buyer_name,
        "invoiceNumber": file.case.invoice_number,
        "invoiceDate": _iso(file.invoice_date),
        "findings": [
            {
                "kind": f.kind,
                "text": finding_text(f, case_numbers),
                "otherCaseId": f.other_case_id,
                "unconfirmed": file.unconfirmed(f),
            }
            for f in file.findings
        ],
        "openExceptions": len(file.open_exceptions),
        "unread": [field_label(key) for key in file.unread],
    }


def records_view(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    held = held_records(session, ctx, today=today)
    return {"today": today.isoformat(), "records": [_record_row(h) for h in held]}


def cases_view(session: Session, ctx: WorkspaceContext, *, period: Period) -> dict[str, Any]:
    """Only cases with something to look at are listed; ``caseCount`` counts all in the period."""
    found = case_files(session, ctx, period)
    rows = [_case_row(f, found.case_numbers) for f in found.files]
    return {
        "requiredDocuments": found.required,
        "chosen": found.chosen,
        "periodFrom": _iso(period.first),
        "periodTo": _iso(period.last),
        "caseCount": len(found.files),
        "undatedCount": sum(f.invoice_date is None for f in found.files),
        "cases": [r for r in rows if r["findings"] or r["openExceptions"] or r["unread"]],
    }
