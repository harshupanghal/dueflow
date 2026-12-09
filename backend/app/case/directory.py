"""Buyers, saved contacts and case creation, listing and reading (BR2.1, BR2.2, FR4.1, NFR1.4, NFR5.2)."""

from __future__ import annotations

import base64
from typing import Any

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.identity.security import is_valid_email, normalise_email
from app.platform.context import Clock, WorkspaceContext, new_id, utc_now
from app.platform.db import scoped
from app.platform.errors import conflict, validation_failed
from app.platform.models import Buyer, BuyerContact, Case, Document, TimelineEvent, Workspace

PAGE_SIZE = 25
_SEARCH_ESCAPE = "\\"

# What each state allows; the owner-only rows are filtered by role in ``allowed_actions``.
_BY_STATE: dict[str, tuple[str, ...]] = {
    "new": ("upload-documents", "add-buyer-email"),
    "documents-ready": ("upload-documents", "add-buyer-email", "run-extraction", "start-values-review"),
    "values-review": ("upload-documents", "add-buyer-email", "run-extraction", "edit-values", "mark-ready-for-checks"),
    "ready-for-checks": ("upload-documents", "add-buyer-email", "edit-values", "run-checks"),
    "checks-complete": (
        "upload-documents", "add-buyer-email", "edit-values", "run-checks", "create-draft", "request-approval",
    ),
    "awaiting-approval": ("view-approval",),
    "sent": ("edit-values", "upload-documents"),
    "accepted": (),
    "closed": (),
}  # fmt: skip
OWNER_ONLY = frozenset({"approve", "reject-approval"})


def allowed_actions(case: Case, role: str) -> list[str]:
    actions = list(_BY_STATE.get(case.state, ()))
    if case.state == "awaiting-approval" and case.send_marker == "none":
        actions += ["approve", "reject-approval"]
    return [a for a in actions if role == "owner" or a not in OWNER_ONLY]


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def _present(view: dict[str, Any]) -> dict[str, Any]:
    """C1 declares optional properties as absent, not null, unless it marks them nullable."""
    return {k: v for k, v in view.items() if v is not None}


def contact_view(contact: BuyerContact) -> dict[str, Any]:
    return _present(
        {
            "contactId": contact.contact_id,
            "name": contact.name,
            "email": contact.email,
            "addedAt": _iso(contact.added_at),
            "changedAt": _iso(contact.changed_at),
        }
    )


def buyer_view(buyer: Buyer, contacts: list[BuyerContact]) -> dict[str, Any]:
    return {
        "buyerId": buyer.buyer_id,
        "name": buyer.name,
        "contacts": [contact_view(c) for c in contacts],
    }


def _clean(value: str, field: str, maximum: int) -> str:
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= maximum:
        raise validation_failed(field, f"Enter 1 to {maximum} characters.")
    return cleaned


def create_buyer(
    session: Session, ctx: WorkspaceContext, name: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    name = _clean(name, "name", 160)
    taken = session.execute(
        select(Buyer.buyer_id).where(
            Buyer.workspace_id == ctx.workspace_id, func.lower(Buyer.name) == name.lower()
        )
    ).first()
    if taken is not None:
        raise conflict("buyer_exists", "A buyer with this name already exists.")
    buyer = Buyer(buyer_id=new_id(), workspace_id=ctx.workspace_id, name=name)
    session.add(buyer)
    session.flush()
    record(session, ctx, "buyer-created", ref=("buyer", buyer.buyer_id), now=now)
    return buyer_view(buyer, [])


def list_buyers(session: Session, ctx: WorkspaceContext) -> list[dict[str, Any]]:
    buyers = scoped(session, ctx, Buyer, "buyer_id").list(order_by=func.lower(Buyer.name))
    contacts = scoped(session, ctx, BuyerContact, "contact_id").list(order_by=BuyerContact.added_at)
    return [buyer_view(b, [c for c in contacts if c.buyer_id == b.buyer_id]) for b in buyers]


def add_contact(
    session: Session,
    ctx: WorkspaceContext,
    buyer_id: str,
    name: str,
    email: str,
    *,
    now: Clock = utc_now,
) -> dict[str, Any]:
    buyer = scoped(session, ctx, Buyer, "buyer_id").require(buyer_id, what="The buyer")
    name = _clean(name, "name", 160)
    address = normalise_email(email)
    if not is_valid_email(address):
        raise validation_failed("email", "Enter a valid email address.")
    exists = session.execute(
        select(BuyerContact.contact_id).where(
            BuyerContact.buyer_id == buyer.buyer_id, func.lower(BuyerContact.email) == address
        )
    ).first()
    if exists is not None:
        raise conflict("contact_exists", "This buyer already has a contact with that address.")
    contact = BuyerContact(
        contact_id=new_id(),
        buyer_id=buyer.buyer_id,
        workspace_id=ctx.workspace_id,
        name=name,
        email=address,
        added_by=ctx.user_id or "",
        added_at=now(),
    )
    session.add(contact)
    session.flush()
    record(session, ctx, "contact-added", ref=("contact", contact.contact_id), now=now)
    return contact_view(contact)


def _next_case_number(session: Session, ctx: WorkspaceContext) -> str:
    """Atomic per-workspace sequence: the UPDATE takes the row lock, so concurrent creates serialise."""
    taken = session.execute(
        update(Workspace)
        .where(Workspace.workspace_id == ctx.workspace_id)
        .values(next_case_seq=Workspace.next_case_seq + 1)
        .returning(Workspace.next_case_seq - 1)
    ).scalar_one()
    return f"C-{int(taken):04d}"


def create_case(
    session: Session,
    ctx: WorkspaceContext,
    buyer_id: str,
    po_reference: str,
    invoice_number: str | None,
    *,
    now: Clock = utc_now,
) -> Case:
    buyer = scoped(session, ctx, Buyer, "buyer_id").require(buyer_id, what="The buyer")
    po = _clean(po_reference, "poReference", 60)
    invoice = invoice_number.strip() if invoice_number and invoice_number.strip() else None
    if invoice is not None and len(invoice) > 60:
        raise validation_failed("invoiceNumber", "Enter at most 60 characters.")
    moment = now()
    case = Case(
        case_id=new_id(),
        workspace_id=ctx.workspace_id,
        case_number=_next_case_number(session, ctx),
        buyer_id=buyer.buyer_id,
        po_reference=po,
        invoice_number=invoice,
        state="new",
        version=1,
        content_version=0,
        send_marker="none",
        acceptance_requested=False,
        deletion_status="none",
        created_by=ctx.user_id or "",
        created_at=moment,
        updated_at=moment,
    )
    session.add(case)
    session.flush()
    case_service.add_timeline(
        session, ctx, case, "case-created", f"Case {case.case_number} created", now=now
    )
    record(session, ctx, "case-created", case_id=case.case_id, ref=("case", case.case_id), now=now)
    return case


def case_view(case: Case, role: str) -> dict[str, Any]:
    view = {
        "caseId": case.case_id,
        "buyerId": case.buyer_id,
        "poReference": case.po_reference,
        "invoiceNumber": case.invoice_number,
        "state": case.state,
        "version": case.version,
        "updatedAt": _iso(case.updated_at),
        "contentVersion": case.content_version,
        "sendMarker": case.send_marker,
        "acceptanceRequested": case.acceptance_requested,
        "closedAt": _iso(case.closed_at),
        "deleteOn": None,
        "caseNumber": case.case_number,
        "deletionStatus": case.deletion_status,
        "allowedActions": allowed_actions(case, role),
    }
    if view["invoiceNumber"] is None:
        del view["invoiceNumber"]  # not nullable in C1: absent when the case has none
    return view


def document_view(doc: Document) -> dict[str, Any]:
    return {
        "documentId": doc.document_id,
        "name": doc.original_name,
        "documentType": doc.document_type,
        "pageCount": doc.page_count,
        "sizeBytes": doc.size_bytes,
        "contentHash": doc.content_hash,
        "uploadedAt": _iso(doc.uploaded_at),
        "uploadedBy": doc.uploaded_by,
    }


def timeline_view(session: Session, ctx: WorkspaceContext, case_id: str) -> list[dict[str, Any]]:
    events = scoped(session, ctx, TimelineEvent, "event_id").list(
        TimelineEvent.case_id == case_id,
        order_by=(TimelineEvent.occurred_at, TimelineEvent.event_id),
    )
    return [
        _present(
            {
                "eventId": e.event_id,
                "time": _iso(e.occurred_at),
                "kind": e.event_type,
                "actorId": e.actor_id,
                "summary": e.summary,
            }
        )
        for e in events
    ]


def case_detail(session: Session, ctx: WorkspaceContext, case_id: str) -> dict[str, Any]:
    """The case with documents and timeline (additive to the contract's Case schema)."""
    case = case_service.get_case(session, ctx, case_id)
    docs = scoped(session, ctx, Document, "document_id").list(
        Document.case_id == case_id, order_by=Document.uploaded_at
    )
    view = case_view(case, ctx.role)
    view["documents"] = [document_view(d) for d in docs]
    view["timeline"] = timeline_view(session, ctx, case_id)
    return view


def _encode_cursor(case: Case) -> str:
    return base64.urlsafe_b64encode(
        f"{case.created_at.isoformat()}|{case.case_id}".encode()
    ).decode()


def _decode_cursor(cursor: str) -> tuple[Any, str]:
    from datetime import datetime

    try:
        stamp, case_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|", 1)
        return datetime.fromisoformat(stamp), case_id
    except (ValueError, UnicodeDecodeError) as exc:
        raise validation_failed("cursor", "The page cursor is not valid.") from exc


def list_cases(
    session: Session,
    ctx: WorkspaceContext,
    *,
    state: str | None = None,
    buyer_id: str | None = None,
    q: str | None = None,
    cursor: str | None = None,
) -> dict[str, Any]:
    conditions: list[Any] = [Case.workspace_id == ctx.workspace_id]
    if state:
        conditions.append(Case.state == state)
    if buyer_id:
        conditions.append(Case.buyer_id == buyer_id)
    if q and q.strip():
        like = "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions.append(
            or_(
                Case.case_number.ilike(like, escape=_SEARCH_ESCAPE),
                Case.po_reference.ilike(like, escape=_SEARCH_ESCAPE),
                Case.invoice_number.ilike(like, escape=_SEARCH_ESCAPE),
            )
        )
    if cursor:
        stamp, last_id = _decode_cursor(cursor)
        conditions.append(
            or_(Case.created_at < stamp, and_(Case.created_at == stamp, Case.case_id < last_id))
        )
    rows = list(
        session.execute(
            select(Case)
            .where(*conditions)
            .order_by(Case.created_at.desc(), Case.case_id.desc())
            .limit(PAGE_SIZE + 1)
        ).scalars()
    )
    page = rows[:PAGE_SIZE]
    return {
        "items": [case_view(c, ctx.role) for c in page],
        "nextCursor": _encode_cursor(page[-1]) if len(rows) > PAGE_SIZE else None,
    }
