"""Row factories for tests that need data in the real database (never mocked)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext, new_id
from app.platform.models import (
    AppUser,
    Buyer,
    BuyerContact,
    Case,
    ConfirmedValue,
    Document,
    ExtractedValue,
    ExtractionRun,
    Job,
    Workspace,
)

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)


def make_workspace(s: Session, name: str = "Acme Supplies") -> Workspace:
    ws = Workspace(workspace_id=new_id(), name=name, created_at=NOW)
    s.add(ws)
    s.flush()
    return ws


def make_user(
    s: Session,
    ws: Workspace,
    *,
    email: str | None = None,
    role: str = "owner",
    active: bool = True,
) -> AppUser:
    u = AppUser(
        user_id=new_id(),
        workspace_id=ws.workspace_id,
        email=email or f"{new_id()[:8]}@example.test",
        role=role,
        status="active" if active else "unverified",
        sign_in_methods=["password"],
        password_hash="not-a-real-hash",
        email_verified_at=NOW if active else None,
        created_at=NOW,
    )
    s.add(u)
    s.flush()
    return u


def make_buyer(s: Session, ws: Workspace, name: str | None = None) -> Buyer:
    b = Buyer(buyer_id=new_id(), workspace_id=ws.workspace_id, name=name or f"Buyer {new_id()[:6]}")
    s.add(b)
    s.flush()
    return b


def make_contact(
    s: Session, ws: Workspace, buyer: Buyer, user: AppUser, email: str = "ap@buyer.example.test"
) -> BuyerContact:
    c = BuyerContact(
        contact_id=new_id(),
        buyer_id=buyer.buyer_id,
        workspace_id=ws.workspace_id,
        name="Accounts Payable",
        email=email,
        added_by=user.user_id,
        added_at=NOW,
    )
    s.add(c)
    s.flush()
    return c


def make_case(
    s: Session,
    ws: Workspace,
    buyer: Buyer,
    user: AppUser,
    *,
    number: str | None = None,
    state: str = "new",
    **extra: Any,
) -> Case:
    values: dict[str, Any] = {
        "case_id": new_id(),
        "workspace_id": ws.workspace_id,
        "case_number": number or f"C-{new_id()[:6]}",
        "buyer_id": buyer.buyer_id,
        "po_reference": "PO-100",
        "state": state,
        "version": 1,
        "content_version": 0,
        "send_marker": "none",
        "acceptance_requested": False,
        "deletion_status": "none",
        "created_by": user.user_id,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(extra)
    c = Case(**values)
    s.add(c)
    s.flush()
    return c


def seed_reviewed_case(
    s: Session,
    ws: Workspace,
    user: AppUser,
    *,
    po_qty: str | None = "100",
    invoice_qty: str | None = "120",
    state: str = "ready-for-checks",
    status: str = "confirmed",
    with_sources: bool = True,
    line_ref: str = "L1",
) -> Case:
    """A case with PO and invoice documents, an extraction and confirmed quantity values (no files)."""
    buyer = make_buyer(s, ws)
    case = make_case(s, ws, buyer, user, state=state, content_version=2)
    job = Job(
        job_id=new_id(), workspace_id=ws.workspace_id, case_id=case.case_id, kind="extraction",
        status="succeeded", created_at=NOW, updated_at=NOW, attempts=1,
    )  # fmt: skip
    s.add(job)
    s.flush()
    for role, qty in (("po", po_qty), ("invoice", invoice_qty)):
        doc = Document(
            document_id=new_id(), workspace_id=ws.workspace_id, case_id=case.case_id,
            document_type=role, content_hash=new_id().replace("-", "") * 2, original_name=f"{role}.pdf",
            mime_type="application/pdf", size_bytes=100, page_count=1, storage_key=f"k/{new_id()}",
            uploaded_by=user.user_id, uploaded_at=NOW, key_id="k1", nonce=b"n" * 12,
        )  # fmt: skip
        s.add(doc)
        s.flush()
        run = ExtractionRun(
            run_id=new_id(), workspace_id=ws.workspace_id, case_id=case.case_id, document_id=doc.document_id,
            job_id=job.job_id, schema_version="1", status="succeeded", started_at=NOW, calls=1,
        )  # fmt: skip
        s.add(run)
        s.flush()
        ev_id = None
        if qty is not None and with_sources:
            ev = ExtractedValue(
                extracted_value_id=new_id(), run_id=run.run_id, workspace_id=ws.workspace_id,
                field_key=f"{role}.line.{line_ref}.quantity", raw_value=qty, source_document_id=doc.document_id,
                page=1, quoted_text=f"{role.upper()} quantity {qty}", confidence=Decimal("0.95"), status="proposed",
            )  # fmt: skip
            s.add(ev)
            s.flush()
            ev_id = ev.extracted_value_id
        if qty is not None:
            s.add(
                ConfirmedValue(
                    confirmed_value_id=new_id(),
                    workspace_id=ws.workspace_id,
                    case_id=case.case_id,
                    field_key=f"{role}.line.{line_ref}.quantity",
                    extracted_value_id=ev_id,
                    money_affecting=True,
                    original_value=qty,
                    current_value=qty,
                    status=status,
                    version=1,
                    confirmed_by=user.user_id if status in ("confirmed", "corrected") else None,
                    confirmed_at=NOW if status in ("confirmed", "corrected") else None,
                )  # fmt: skip
            )
    s.flush()
    return case


def ctx_for(ws: Workspace, user: AppUser, request_id: str = "test-request") -> WorkspaceContext:
    return WorkspaceContext(
        workspace_id=ws.workspace_id, user_id=user.user_id, role=user.role, request_id=request_id
    )
