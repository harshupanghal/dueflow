"""What an audit entry is about: its name today and the page that shows it.

The log itself holds ids only and never changes. Names are looked up when it is read, one query for
each kind of thing on the page, so a renamed purchase shows its new name and a deleted one none.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.platform.context import WorkspaceContext
from app.platform.invite_models import Invite
from app.platform.models import (
    AppUser,
    AuditEntry,
    Buyer,
    BuyerContact,
    Case,
    CompanyDocument,
    Connection,
    DataSource,
    Document,
    MaterialList,
    OrderDispatch,
    OrderReceipt,
    PaymentStatement,
    Purchase,
    PurchaseOrder,
    Quotation,
    RecordCopy,
    RequiredRecord,
    SalesOrder,
    StockList,
    Vendor,
    WorkList,
)

type Column = InstrumentedAttribute[Any]


@dataclass(frozen=True)
class Subject:
    name: str
    kind: str  # the kind of record whose page shows it
    record_id: str


@dataclass(frozen=True)
class _Kind:
    key: Column
    name: Column
    # The record on whose page it is shown; None when it has a page or a list of its own.
    shown_on: tuple[str, Column] | None = None


_KINDS: dict[str, _Kind] = {
    "case": _Kind(Case.case_id, Case.case_number),
    "document": _Kind(Document.document_id, Document.original_name, ("case", Document.case_id)),
    "buyer": _Kind(Buyer.buyer_id, Buyer.name),
    "contact": _Kind(BuyerContact.contact_id, BuyerContact.name),
    "payment_statement": _Kind(PaymentStatement.statement_id, PaymentStatement.original_name),
    "vendor": _Kind(Vendor.vendor_id, Vendor.name),
    "purchase": _Kind(Purchase.purchase_id, Purchase.title),
    "quotation": _Kind(
        Quotation.quotation_id, Quotation.reference, ("purchase", Quotation.purchase_id)
    ),
    "purchase_order": _Kind(
        PurchaseOrder.order_id, PurchaseOrder.reference, ("quotation", PurchaseOrder.quotation_id)
    ),
    "order_receipt": _Kind(
        OrderReceipt.receipt_id, OrderReceipt.reference, ("purchase_order", OrderReceipt.order_id)
    ),
    "sales_order": _Kind(SalesOrder.sales_order_id, SalesOrder.reference),
    "order_dispatch": _Kind(
        OrderDispatch.dispatch_id,
        OrderDispatch.reference,
        ("sales_order", OrderDispatch.sales_order_id),
    ),
    "material_list": _Kind(
        MaterialList.list_id,
        MaterialList.original_name,
        ("sales_order", MaterialList.sales_order_id),
    ),
    "stock_list": _Kind(StockList.list_id, StockList.original_name),
    "work_list": _Kind(WorkList.list_id, WorkList.original_name),
    "required_record": _Kind(RequiredRecord.required_id, RequiredRecord.name),
    "record_copy": _Kind(
        RecordCopy.copy_id, RecordCopy.original_name, ("required_record", RecordCopy.required_id)
    ),
    "company_document": _Kind(CompanyDocument.document_id, CompanyDocument.title),
    "data_source": _Kind(DataSource.source_id, DataSource.name),
    "connection": _Kind(Connection.connection_id, Connection.label),
    "user": _Kind(AppUser.user_id, AppUser.email),
    "invite": _Kind(Invite.invite_id, Invite.email),
}


def _look_up(
    session: Session, ctx: WorkspaceContext, kind: str, ids: Iterable[str]
) -> dict[str, Subject]:
    """The records of one kind that still exist in this workspace."""
    wanted = _KINDS[kind]
    parent_kind, parent_key = wanted.shown_on or (None, wanted.key)
    model: Any = wanted.key.class_
    rows = list(
        session.execute(
            select(wanted.key, wanted.name, parent_key).where(
                model.workspace_id == ctx.workspace_id, wanted.key.in_(set(ids))
            )
        )
    )
    if parent_kind is None:
        return {key: Subject(name, kind, key) for key, name, _ in rows}
    parents = _look_up(session, ctx, parent_kind, {parent for _, _, parent in rows})
    found = {}
    for key, name, parent_id in rows:
        parent = parents.get(parent_id)
        if parent is not None:
            found[key] = Subject(name or parent.name, parent.kind, parent.record_id)
    return found


def subjects(
    session: Session, ctx: WorkspaceContext, entries: Iterable[AuditEntry]
) -> dict[str, Subject]:
    """What each entry is about, by entry id: the record it names, else the case it happened in."""
    entries = list(entries)
    ids: dict[str, set[str]] = defaultdict(set)
    for e in entries:
        if e.ref_entity_type in _KINDS and e.ref_entity_id:
            ids[e.ref_entity_type].add(e.ref_entity_id)
        if e.case_id:
            ids["case"].add(e.case_id)
    known = {kind: _look_up(session, ctx, kind, wanted) for kind, wanted in ids.items()}
    about = {}
    for e in entries:
        named = known.get(e.ref_entity_type or "", {}).get(e.ref_entity_id or "")
        subject = named or known.get("case", {}).get(e.case_id or "")
        if subject is not None:
            about[e.audit_entry_id] = subject
    return about


def people(session: Session, ctx: WorkspaceContext) -> dict[str, str]:
    """Everyone who is or was in the workspace, by what they are called."""
    rows = session.execute(
        select(AppUser.user_id, AppUser.display_name, AppUser.email)
        .where(AppUser.workspace_id == ctx.workspace_id)
        .order_by(AppUser.email)
    )
    return {user_id: name or email for user_id, name, email in rows}
