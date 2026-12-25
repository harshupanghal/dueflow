"""Which part of the business an audit action belongs to, for narrowing the log."""

from __future__ import annotations

_ACTIONS: dict[str, tuple[str, ...]] = {
    "cases": (
        "buyer-created",
        "contact-added",
        "contact-changed",
        "case-created",
        "document-uploaded",
        "document-viewed",
        "extraction-run",
        "value-confirmed",
        "value-corrected",
        "value-entered",
        "line-matched",
        "check-run",
        "exception-created",
        "exception-addressed",
        "exception-resolved",
        "exception-reopened",
        "state-changed",
    ),
    "approvals": (
        "draft-created",
        "draft-edited",
        "approval-requested",
        "approval-approved",
        "approval-rejected",
        "approval-voided",
        "send-attempted",
        "send-result",
    ),
    "payments": (
        "payment-statement-ingested",
        "payment-match-resolved",
        "adjustment-recorded",
        "adjustment-removed",
    ),
    "orders": (
        "sales-order-added",
        "sales-order-removed",
        "sales-order-planned",
        "sales-order-assigned",
        "dispatch-recorded",
        "dispatch-delivered",
        "dispatch-removed",
        "materials-imported",
        "supplies-linked",
    ),
    "stock": (
        "stock-imported",
        "work-imported",
        "work-hours-set",
        "source-added",
        "source-read",
        "source-removed",
    ),
    "procurement": (
        "vendor-created",
        "purchase-created",
        "quotation-added",
        "quotation-removed",
        "order-checked",
        "order-removed",
        "receipt-recorded",
        "receipt-removed",
    ),
    "records": (
        "record-required",
        "record-requirement-removed",
        "record-copy-added",
        "record-copy-removed",
        "record-copy-viewed",
        "case-documents-chosen",
        "pack-downloaded",
    ),
    "knowledge": (
        "knowledge-document-added",
        "knowledge-document-approved",
        "knowledge-document-removed",
        "knowledge-document-viewed",
    ),
    "access": (
        "sign-up",
        "email-verified",
        "sign-in",
        "sign-in-refused",
        "sign-in-changed",
        "reset-requested",
        "reset-completed",
        "user-invited",
        "invite-accepted",
        "role-changed",
        "user-removed",
        "authorization-refused",
        "ai-processing-changed",
        "workspace-renamed",
        "workspace-closed",
        "workspace-restored",
    ),
}
AREAS = tuple(_ACTIONS)
AREA_OF = {action: area for area, actions in _ACTIONS.items() for action in actions}


def actions_in(area: str) -> tuple[str, ...]:
    return _ACTIONS[area]
