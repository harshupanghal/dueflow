"""Step 4: each unique and check constraint of entities.md rejects a bad row, and migrations round-trip."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.platform.context import new_id
from app.platform.db import Database
from app.platform.models import (
    ApprovalRequest,
    Base,
    Case,
    ConfirmedValue,
    Document,
    Draft,
    ExplanationStatement,
    RuleSet,
    SendAttempt,
    Workspace,
)
from tests.u1.conftest import TEST_DATABASE_URL, alembic_config, reset_schema
from tests.u1.factories import (
    NOW,
    make_buyer,
    make_case,
    make_contact,
    make_user,
    make_workspace,
)

pytestmark = pytest.mark.db


def rejected(db: Database, build: Callable[[Session], None]) -> None:
    """The statement built by ``build`` must be refused by the database."""
    with pytest.raises(IntegrityError), db.begin() as s:
        build(s)


@pytest.fixture()
def base(migrated_db: Database):
    """A workspace with an owner, a buyer, a contact and a case, committed."""
    with migrated_db.begin() as s:
        ws = make_workspace(s)
        owner = make_user(s, ws)
        buyer = make_buyer(s, ws)
        contact = make_contact(s, ws, buyer, owner)
        case = make_case(s, ws, buyer, owner, number=f"C-{new_id()[:8]}")
        return {
            "ws": ws.workspace_id,
            "user": owner.user_id,
            "buyer": buyer.buyer_id,
            "contact": contact.contact_id,
            "case": case.case_id,
            "buyer_name": buyer.name,
            "case_number": case.case_number,
            "email": owner.email,
        }


def test_every_entity_table_exists_after_migration(migrated_db: Database) -> None:
    tables = set(inspect(migrated_db.engine).get_table_names())
    expected = {
        "workspace", "app_user", "verification_token", "session", "buyer", "buyer_contact", "case",
        "timeline_event", "reply", "document", "job", "extraction_run", "extracted_value", "confirmed_value",
        "value_change", "rule_set", "check_run", "check_result", "case_exception",
        "explanation_statement", "draft", "approval_request", "send_attempt", "audit_entry",
        "rate_counter", "deletion_record", "invite", "line_match", "password_reset_token",
        "payment_statement", "bank_transaction", "payment_match", "case_adjustment",
        "payment_allocation", "vendor", "purchase", "quotation", "purchase_order",
        "procurement_line", "order_receipt", "order_receipt_line",
        "sales_order", "sales_order_line", "order_milestone", "order_dispatch",
        "order_dispatch_line", "material_list", "material_line", "order_supply",
        "stock_list", "stock_row", "work_list", "work_row", "work_centre",
        "required_record", "record_copy", "case_document_choice",
        "company_document", "document_passage", "data_source", "connection", "tally_delivery",
    }  # fmt: skip
    assert expected <= tables
    assert {t.name for t in Base.metadata.sorted_tables} == expected


def test_rule_set_skeleton_1_is_seeded(migrated_db: Database) -> None:
    with migrated_db.begin() as s:
        rs = s.get(RuleSet, "skeleton-1")
        assert rs is not None and "PO_INVOICE_QUANTITY" in rs.description


def test_user_email_unique_and_lowercase(migrated_db: Database, base) -> None:
    rejected(migrated_db, lambda s: make_user(s, s.get(Workspace, base["ws"]), email=base["email"]))
    rejected(
        migrated_db,
        lambda s: make_user(s, s.get(Workspace, base["ws"]), email="Upper@Example.test"),
    )


def test_user_active_iff_verified(migrated_db: Database, base) -> None:
    def bad(s: Session) -> None:
        u = make_user(s, s.get(Workspace, base["ws"]), active=False)
        s.execute(text("update app_user set status='active' where user_id=:i"), {"i": u.user_id})

    rejected(migrated_db, bad)


def test_workspace_ai_flag_requires_consent_record(migrated_db: Database) -> None:
    rejected(
        migrated_db,
        lambda s: s.add(
            Workspace(workspace_id=new_id(), name="X", created_at=NOW, ai_processing_enabled=True)
        ),
    )


def test_buyer_name_unique_per_workspace_case_insensitive(migrated_db: Database, base) -> None:
    rejected(
        migrated_db,
        lambda s: make_buyer(s, s.get(Workspace, base["ws"]), base["buyer_name"].upper()),
    )
    with migrated_db.begin() as s:  # the same name in another workspace is fine
        make_buyer(s, make_workspace(s, "Other"), base["buyer_name"])


def test_contact_unique_per_buyer_and_email(migrated_db: Database, base) -> None:
    def dup(s: Session) -> None:
        from app.platform.models import AppUser, Buyer

        make_contact(
            s, s.get(Workspace, base["ws"]), s.get(Buyer, base["buyer"]), s.get(AppUser, base["user"]),
            email="ap@buyer.example.test",
        )  # fmt: skip

    rejected(migrated_db, dup)


def test_case_number_unique_per_workspace(migrated_db: Database, base) -> None:
    def dup(s: Session) -> None:
        from app.platform.models import AppUser, Buyer

        make_case(
            s, s.get(Workspace, base["ws"]), s.get(Buyer, base["buyer"]), s.get(AppUser, base["user"]),
            number=base["case_number"],
        )  # fmt: skip

    rejected(migrated_db, dup)


def test_case_buyer_must_be_in_same_workspace(migrated_db: Database, base) -> None:
    def cross(s: Session) -> None:
        from app.platform.models import AppUser, Buyer

        other = make_workspace(s, "Other 2")
        make_case(s, other, s.get(Buyer, base["buyer"]), s.get(AppUser, base["user"]))

    rejected(migrated_db, cross)


@pytest.mark.parametrize(
    "sql",
    [
        "update \"case\" set state='bogus' where case_id=:c",
        "update \"case\" set send_marker='pending' where case_id=:c",  # state is not awaiting-approval
        "update \"case\" set state='awaiting-approval', send_marker='pending' where case_id=:c",  # no refs
        'update "case" set version=0 where case_id=:c',
        'update "case" set content_version=-1 where case_id=:c',
        "update \"case\" set deletion_status='x' where case_id=:c",
    ],
)
def test_case_check_constraints(migrated_db: Database, base, sql: str) -> None:
    rejected(migrated_db, lambda s: s.execute(text(sql), {"c": base["case"]}))


def _document(base, **kw) -> Document:
    values = dict(
        document_id=new_id(), workspace_id=base["ws"], case_id=base["case"], document_type="po",
        content_hash="a" * 64, original_name="po.pdf", mime_type="application/pdf", size_bytes=100,
        page_count=1, storage_key=f"k/{new_id()}", uploaded_by=base["user"], uploaded_at=NOW,
        key_id="k1", nonce=b"n" * 12,
    )  # fmt: skip
    values.update(kw)
    return Document(**values)


def test_document_uniques_and_checks(migrated_db: Database, base) -> None:
    with migrated_db.begin() as s:
        s.add(_document(base))
    rejected(migrated_db, lambda s: s.add(_document(base, document_type="invoice")))  # same hash
    rejected(migrated_db, lambda s: s.add(_document(base, content_hash="b" * 64)))  # second po
    rejected(
        migrated_db, lambda s: s.add(_document(base, document_type="x", content_hash="c" * 64))
    )
    rejected(
        migrated_db,
        lambda s: s.add(
            _document(base, size_bytes=0, content_hash="d" * 64, document_type="invoice")
        ),
    )
    rejected(
        migrated_db,
        lambda s: s.add(
            _document(base, size_bytes=10485761, content_hash="e" * 64, document_type="invoice")
        ),
    )
    rejected(
        migrated_db,
        lambda s: s.add(
            _document(base, mime_type="image/gif", content_hash="f" * 64, document_type="invoice")
        ),
    )


def test_confirmed_value_constraints(migrated_db: Database, base) -> None:
    def cv(**kw) -> ConfirmedValue:
        values = dict(
            confirmed_value_id=new_id(), workspace_id=base["ws"], case_id=base["case"],
            field_key=f"po.line.{new_id()[:4]}.quantity", money_affecting=True, status="unconfirmed",
            current_value="5", original_value="5", version=1,
        )  # fmt: skip
        values.update(kw)
        return ConfirmedValue(**values)

    with migrated_db.begin() as s:
        s.add(cv(field_key="po.line.L1.quantity"))
    rejected(
        migrated_db, lambda s: s.add(cv(field_key="po.line.L1.quantity"))
    )  # unique (case, field)
    rejected(migrated_db, lambda s: s.add(cv(status="confirmed")))  # no confirmer
    rejected(migrated_db, lambda s: s.add(cv(status="unconfirmed", current_value=None)))
    rejected(migrated_db, lambda s: s.add(cv(status="unresolved", current_value="5")))
    rejected(migrated_db, lambda s: s.add(cv(status="weird")))
    rejected(migrated_db, lambda s: s.add(cv(version=0)))


def _draft(base) -> Draft:
    return Draft(
        draft_id=new_id(), workspace_id=base["ws"], case_id=base["case"], exception_ids=["e"],
        subject="s", body="b", citations=[], attachment_document_ids=[], status="draft", version=1,
        created_by=base["user"], created_at=NOW, updated_at=NOW,
    )  # fmt: skip


def test_draft_and_approval_constraints(migrated_db: Database, base) -> None:
    with migrated_db.begin() as s:
        d = _draft(base)
        s.add(d)
        d_id = d.draft_id
    rejected(migrated_db, lambda s: s.add(_bad_draft(base, subject="")))
    rejected(migrated_db, lambda s: s.add(_bad_draft(base, body="")))
    rejected(migrated_db, lambda s: s.add(_bad_draft(base, status="nope")))

    def approval(**kw) -> ApprovalRequest:
        values = dict(
            approval_id=new_id(), workspace_id=base["ws"], draft_id=d_id, case_content_version=0,
            status="requested", requested_by=base["user"], requested_at=NOW,
        )  # fmt: skip
        values.update(kw)
        return ApprovalRequest(**values)

    with migrated_db.begin() as s:
        s.add(approval())
    rejected(migrated_db, lambda s: s.add(approval()))  # one requested approval per draft
    rejected(migrated_db, lambda s: s.add(approval(status="approved")))  # incomplete approval
    rejected(migrated_db, lambda s: s.add(approval(status="rejected")))  # reason required


def _bad_draft(base, **kw) -> Draft:
    d = _draft(base)
    for k, v in kw.items():
        setattr(d, k, v)
    return d


def test_send_attempt_unique_per_approval(migrated_db: Database, base) -> None:
    with migrated_db.begin() as s:
        d = _draft(base)
        s.add(d)
        s.flush()
        a = ApprovalRequest(
            approval_id=new_id(), workspace_id=base["ws"], draft_id=d.draft_id, case_content_version=0,
            status="voided", requested_by=base["user"], requested_at=NOW,
        )  # fmt: skip
        s.add(a)
        s.flush()
        approval_id = a.approval_id

    def attempt(status: str = "pending") -> SendAttempt:
        return SendAttempt(
            send_attempt_id=new_id(), workspace_id=base["ws"], case_id=base["case"],
            approval_id=approval_id, recipient_address="ap@buyer.example.test", status=status,
            attempted_at=NOW,
        )  # fmt: skip

    with migrated_db.begin() as s:
        s.add(attempt())
    rejected(migrated_db, lambda s: s.add(attempt()))
    rejected(migrated_db, lambda s: s.add(attempt("odd")))


def test_statement_needs_a_source(migrated_db: Database, base) -> None:
    from app.platform.models import CaseException

    with migrated_db.begin() as s:
        from app.platform.models import CheckResult, CheckRun

        run = CheckRun(
            check_run_id=new_id(), workspace_id=base["ws"], case_id=base["case"],
            rule_set_version="skeleton-1", case_content_version=0, inputs_hash="a" * 64,
            ran_by=base["user"], ran_at=NOW,
        )  # fmt: skip
        s.add(run)
        s.flush()
        res = CheckResult(
            check_result_id=new_id(), check_run_id=run.check_run_id, rule_id="PO_INVOICE_QUANTITY",
            line_ref="L1", outcome="fail", compared_values={}, missing_items=[],
        )  # fmt: skip
        s.add(res)
        s.flush()
        exc = CaseException(
            exception_id=new_id(), workspace_id=base["ws"], case_id=base["case"],
            check_result_id=res.check_result_id, issue="i", compared_values={}, unknowns=[],
            not_verified=["buyer-receipt-status"], likely_owner="x", next_step="y", created_at=NOW,
            category="quantity-mismatch", severity="high", uncertainty="confirmed",
        )  # fmt: skip
        s.add(exc)
        s.flush()
        exception_id = exc.exception_id
    rejected(
        migrated_db,
        lambda s: s.add(
            ExplanationStatement(
                statement_id=new_id(), exception_id=exception_id, text="t", source_refs=[]
            )
        ),
    )
    with migrated_db.begin() as s:
        s.add(
            ExplanationStatement(
                statement_id=new_id(),
                exception_id=exception_id,
                text="t",
                source_refs=[{"documentId": "d"}],
            )
        )


def test_no_code_path_updates_or_deletes_audit_entries() -> None:
    """BR10.3: the application code has no update or delete of AuditEntry."""
    pattern = re.compile(
        r"(update|delete)\(\s*AuditEntry|session\.delete\(\s*\w*audit|delete from audit_entry", re.I
    )
    app_root = Path(__file__).resolve().parents[3] / "app"
    offenders = [
        str(p)
        for p in app_root.rglob("*.py")
        if "migrations" not in p.parts and pattern.search(p.read_text())
    ]
    assert offenders == []


def test_migration_up_down_up(engine: Engine) -> None:
    import os

    reset_schema(engine)
    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    cfg = alembic_config()
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    with engine.connect() as conn:
        remaining = set(inspect(conn).get_table_names()) - {"alembic_version"}
    assert remaining == set()
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert "audit_entry" in inspect(conn).get_table_names()
        assert set(conn.execute(select(RuleSet.rule_set_version)).scalars()) == {
            "skeleton-1",
            "full-1",
            "full-2",
        }
    assert Case.__tablename__ == "case"
