"""Fixed wording of the document findings, used on the page and in the exception pack. No AI."""

from __future__ import annotations

from collections.abc import Mapping

from app.compliance.case_checks import Finding

DOCUMENTS = {
    "po": "purchase order",
    "invoice": "invoice",
    "delivery-evidence": "delivery proof",
    "buyer-receipt": "buyer's goods receipt",
    "buyer-email": "buyer's email",
    "other": "other document",
}
_FIELDS = {
    "po.poReference": "PO number on the purchase order",
    "po.poDate": "date of the purchase order",
    "invoice.poReference": "PO number on the invoice",
    "invoice.invoiceNumber": "number on the invoice",
    "invoice.invoiceDate": "date of the invoice",
    "delivery.deliveryDate": "date of the delivery",
    "receipt.receiptDate": "date of the goods receipt",
}


def field_label(key: str) -> str:
    return _FIELDS[key]


def finding_text(finding: Finding, case_numbers: Mapping[str, str]) -> str:
    """One sentence saying what is missing or which two things differ."""
    other = case_numbers.get(finding.other_case_id or "", "")
    match finding.kind:
        case "missing-document":
            return f"No {DOCUMENTS[finding.subject]} in the case"
        case "reference-differs":
            return (
                f"The {field_label(finding.subject)} is {finding.right}; "
                f"the case says {finding.left}"
            )
        case "date-order":
            earlier, later = finding.subject.split()
            return (
                f"The {field_label(later)} is {finding.right}, "
                f"before the {field_label(earlier)}, {finding.left}"
            )
        case "invoice-number-reused":
            return f"Invoice number {finding.left} is also on case {other}"
        case _:
            return f"The {DOCUMENTS[finding.subject]} file is also in case {other}"
