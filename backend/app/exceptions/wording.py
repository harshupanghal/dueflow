"""Fixed wording of each rule's exception (BR6.1). Pure: no AI writes any of it.

``statement`` is used only when every compared value has a source (checked by the caller).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Wording:
    issue: str
    next_step: str
    statement: str


@dataclass(frozen=True)
class Classification:
    """A rule's fixed category, severity and likely owner (BR6.1 generalization). Pure: no AI."""

    category: str
    severity: str
    likely_owner: str


# rule -> (issue, next step, statement). "{line}" is the line reference; the rest are compared values.
_TEXT: dict[str, tuple[str, str, str]] = {
    "PO_INVOICE_REFERENCE": (
        "Invoice quotes a different PO reference",
        "Ask the buyer to confirm the PO reference",
        "Invoice states PO reference {invoiceValue}; PO states {poValue}.",
    ),
    "DATE_PO_VALIDITY": (
        "Invoice date is after the PO validity date",
        "Ask the buyer to extend or reissue the PO",
        "Invoice is dated {invoiceDate}; the PO is valid till {poValidTill}.",
    ),
    "PO_INVOICE_QUANTITY": (
        "Invoice quantity differs from PO quantity for line {line}",
        "Ask the buyer to confirm the correct quantity for line {line}",
        "Invoice line {line} states quantity {invoiceQuantity}; "
        "PO line {line} states quantity {poQuantity}.",
    ),
    "PO_INVOICE_UNIT_PRICE": (
        "Invoice unit price differs from PO unit price for line {line}",
        "Ask the buyer to confirm the agreed price for line {line}",
        "Invoice line {line} states unit price {invoiceValue}; PO line {line} states {poValue}.",
    ),
    "PO_INVOICE_LINE_TOTAL": (
        "Invoice line total differs from PO line total for line {line}",
        "Check the quantity and price of line {line} with the buyer",
        "Invoice line {line} totals {invoiceValue}; PO line {line} totals {poValue}.",
    ),
    "PO_INVOICE_TOTAL": (
        "Invoice total differs from PO total",
        "Confirm the order value with the buyer",
        "Invoice total is {invoiceValue}; PO total is {poValue}.",
    ),
    "INVOICE_LINE_ARITHMETIC": (
        "Invoice arithmetic is wrong for line {line}",
        "Correct and reissue the invoice",
        "Invoice line {line} states total {statedLineTotal} and tax {statedTaxAmount}; "
        "the calculation gives {expectedLineTotal} and {expectedTaxAmount}.",
    ),
    "INVOICE_TOTAL_ARITHMETIC": (
        "Invoice totals do not add up",
        "Correct and reissue the invoice",
        "Invoice states total {statedInvoiceTotal}; its lines and tax add up to "
        "{expectedInvoiceTotal}.",
    ),
    "INVOICE_DELIVERY_QUANTITY": (
        "Invoice quantity differs from delivered quantity for line {line}",
        "Check the delivery challan for line {line} with the buyer",
        "Invoice line {line} states quantity {invoiceQuantity}; "
        "the delivery challan states {deliveredQuantity}.",
    ),
    "INVOICE_RECEIPT_QUANTITY": (
        "Invoice quantity differs from received quantity for line {line}",
        "Ask the buyer to confirm the received quantity for line {line}",
        "Invoice line {line} states quantity {invoiceQuantity}; "
        "the goods receipt states {receivedQuantity}.",
    ),
    "REVIEW_PARTIAL_PAYMENT": (
        "The buyer says they paid only part: needs your review",
        "Check the payment received before asking for the rest",
        "The buyer's email reports a part payment.",
    ),
    "EMAIL_CONFLICT": (
        "The buyer's email and the goods receipt disagree on line {line}",
        "Ask the buyer to confirm the received quantity for line {line}",
        "The goods receipt states {receivedQuantity}; the buyer's email states {emailQuantity}.",
    ),
    "REVIEW_PARTIAL_DELIVERY": (
        "Partial delivery on line {line}: needs your review",
        "Confirm what was delivered before asking for payment of line {line}",
        "Invoice line {line} states quantity {invoiceQuantity}; less has been delivered so far.",
    ),
}


# rule -> (category, severity, likely owner). Owner names who on the buyer's side (or, for an
# invoice-arithmetic error, on the supplier's own side) is likely able to resolve the issue.
_CLASSIFICATION: dict[str, Classification] = {
    "PO_INVOICE_REFERENCE": Classification(
        "reference-mismatch", "high", "Buyer's AP / procurement team"
    ),
    "DATE_PO_VALIDITY": Classification("date-issue", "medium", "Buyer's procurement team"),
    "PO_INVOICE_QUANTITY": Classification(
        "quantity-mismatch", "high", "Buyer's AP / procurement team"
    ),
    "PO_INVOICE_UNIT_PRICE": Classification(
        "amount-mismatch", "high", "Buyer's AP / procurement team"
    ),
    "PO_INVOICE_LINE_TOTAL": Classification(
        "amount-mismatch", "high", "Buyer's AP / procurement team"
    ),
    "PO_INVOICE_TOTAL": Classification("amount-mismatch", "high", "Buyer's AP / procurement team"),
    "INVOICE_LINE_ARITHMETIC": Classification(
        "arithmetic-error", "high", "Your own accounts team (correct and reissue the invoice)"
    ),
    "INVOICE_TOTAL_ARITHMETIC": Classification(
        "arithmetic-error", "high", "Your own accounts team (correct and reissue the invoice)"
    ),
    "INVOICE_DELIVERY_QUANTITY": Classification(
        "quantity-mismatch", "high", "Buyer's receiving / warehouse team"
    ),
    "INVOICE_RECEIPT_QUANTITY": Classification(
        "quantity-mismatch", "high", "Buyer's receiving / warehouse team"
    ),
    "REVIEW_PARTIAL_DELIVERY": Classification(
        "quantity-mismatch", "medium", "Buyer's receiving / warehouse team"
    ),
    "REVIEW_PARTIAL_PAYMENT": Classification(
        "payment-discrepancy", "medium", "Buyer's AP / finance team"
    ),
    "EMAIL_CONFLICT": Classification(
        "quantity-mismatch", "medium", "Buyer's receiving / warehouse team"
    ),
}


def classify(rule_id: str, compared: Mapping[str, str]) -> Classification:
    """The category, severity and likely owner for one result. Pure, versioned with the rule set."""
    return _CLASSIFICATION["EMAIL_CONFLICT" if "emailQuantity" in compared else rule_id]


def explain(rule_id: str, line_ref: str, compared: Mapping[str, str]) -> Wording:
    """The wording for one result. A result with no compared values has no statement."""
    issue, next_step, statement = _TEXT[
        "EMAIL_CONFLICT" if "emailQuantity" in compared else rule_id
    ]
    values = {**compared, "line": line_ref}
    return Wording(
        issue.format_map(values),
        next_step.format_map(values),
        statement.format_map(values) if compared else "",
    )
