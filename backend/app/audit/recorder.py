"""Audit write (C4, BR10.1 to BR10.4).

``record`` writes in the caller's open transaction and flushes at once, so a failed insert raises
inside the action and the action fails with it. Entries hold ids, action names and outcomes only:
the reference id must look like an id or a hash, so field values and document text cannot get in.
There is deliberately no update or delete operation (BR10.3); the only reader is for tests.
"""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.models import AuditEntry

AUDIT_ACTIONS = frozenset(
    {
        "sign-up",
        "user-invited",
        "line-matched",
        "reset-requested",
        "reset-completed",
        "invite-accepted",
        "role-changed",
        "user-removed",
        "email-verified",
        "sign-in",
        "sign-in-refused",
        "authorization-refused",
        "ai-processing-changed",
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
        "check-run",
        "exception-created",
        "exception-addressed",
        "exception-resolved",
        "exception-reopened",
        "draft-created",
        "draft-edited",
        "approval-requested",
        "approval-approved",
        "approval-rejected",
        "approval-voided",
        "send-attempted",
        "send-result",
        "state-changed",
        "payment-statement-ingested",
        "payment-statement-rechecked",
        "payment-match-resolved",
        "adjustment-recorded",
        "adjustment-removed",
        "vendor-created",
        "purchase-created",
        "quotation-added",
        "quotation-removed",
        "order-checked",
        "order-removed",
        "receipt-recorded",
        "receipt-removed",
        "sales-order-added",
        "sales-order-removed",
        "sales-order-planned",
        "sales-order-assigned",
        "dispatch-recorded",
        "dispatch-delivered",
        "dispatch-removed",
        "materials-imported",
        "supplies-linked",
        "stock-imported",
        "work-imported",
        "work-hours-set",
        "record-required",
        "record-requirement-removed",
        "record-copy-added",
        "record-copy-removed",
        "record-copy-viewed",
        "knowledge-document-added",
        "knowledge-document-approved",
        "knowledge-document-removed",
        "knowledge-document-viewed",
        "case-documents-chosen",
        "pack-downloaded",
        "sign-in-changed",
        "workspace-renamed",
        "workspace-closed",
        "workspace-restored",
        "source-added",
        "source-read",
        "source-daily-set",
        "source-removed",
        "connection-added",
        "connection-changed",
        "connection-removed",
        "gst-number-set",
        "gst-number-checked",
    }
)
OUTCOMES = frozenset({"success", "refused", "failed"})
REF_TYPES = frozenset(
    {
        "workspace",
        "user",
        "invite",
        "line_match",
        "buyer",
        "contact",
        "case",
        "document",
        "job",
        "confirmed_value",
        "check_run",
        "exception",
        "draft",
        "approval",
        "send_attempt",
        "session",
        "payment_statement",
        "payment_match",
        "adjustment",
        "vendor",
        "purchase",
        "quotation",
        "purchase_order",
        "order_receipt",
        "sales_order",
        "order_dispatch",
        "material_list",
        "stock_list",
        "work_list",
        "required_record",
        "record_copy",
        "company_document",
        "data_source",
        "connection",
    }
)
_ID_PATTERN = re.compile(r"^[0-9a-fA-F-]{1,64}$")


class AuditError(RuntimeError):
    """A defect: an entry that could hold text, or an action outside the controlled list."""


def record(
    session: Session,
    ctx: WorkspaceContext,
    action: str,
    *,
    case_id: str | None = None,
    outcome: str = "success",
    ref: tuple[str, str] | None = None,
    now: Clock = utc_now,
) -> str:
    """Write one entry in ``session``'s transaction and return its id."""
    if action not in AUDIT_ACTIONS:
        raise AuditError(f"unknown audit action {action!r}")
    if outcome not in OUTCOMES:
        raise AuditError(f"unknown audit outcome {outcome!r}")
    if ref is not None and (ref[0] not in REF_TYPES or not _ID_PATTERN.match(ref[1])):
        raise AuditError("an audit reference must be an entity type and an id, never text")
    entry = AuditEntry(
        audit_entry_id=new_id(),
        workspace_id=ctx.workspace_id,
        actor_id=ctx.user_id,
        action=action,
        case_id=case_id,
        outcome=outcome,
        ref_entity_type=ref[0] if ref else None,
        ref_entity_id=ref[1] if ref else None,
        request_id=ctx.request_id,
        occurred_at=now(),
    )
    session.add(entry)
    session.flush()
    return entry.audit_entry_id


def entries_for_test(session: Session, workspace_id: str) -> list[AuditEntry]:
    """Test-only reader (BR10.3): the public read is U3."""
    stmt = (
        select(AuditEntry)
        .where(AuditEntry.workspace_id == workspace_id)
        .order_by(AuditEntry.occurred_at, AuditEntry.audit_entry_id)
    )
    return list(session.execute(stmt).scalars())
