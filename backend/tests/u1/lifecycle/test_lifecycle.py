"""Lifecycle actions, deletion with purge, and the periodic maintenance (FR11, FR13)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.approval import send_flow
from app.delivery.doubles import FailingMail
from app.delivery.mail import FileMailbox
from app.documents.store import LocalEncryptedStore
from app.identity import security as sec
from app.lifecycle.maintenance import run_maintenance
from app.main import create_app
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import AuditEntry, Base, SendAttempt
from app.platform.retention_models import DeletionRecord
from tests.u1.apihelp import PASSWORD, PO_LINES, build_pdf, extracted_case, new_case, signed_in
from tests.u1.approval.world import seed_approval

pytestmark = pytest.mark.db


@pytest.fixture(autouse=True)
def clean(migrated_db: Database):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))


def client_for(settings, db, tmp_path, role="owner", **kw):
    return signed_in(settings, db, tmp_path, f"{role}@acme.example.test", role=role, **kw)


def rows_for_case(db: Database, case_id: str) -> dict[str, int]:
    """Every table that carries a case id, except the two that must outlive the case."""
    keep = {"audit_entry", "deletion_record"}
    with db.begin() as s:
        return {
            t.name: s.execute(
                select(func.count()).select_from(t).where(t.c.case_id == case_id)
            ).scalar_one()
            for t in Base.metadata.tables.values()
            if "case_id" in t.c and t.name not in keep
        }


def total_rows(db: Database) -> dict[str, int]:
    names = (
        "extracted_value",
        "value_change",
        "check_result",
        "explanation_statement",
        "approval_request",
    )
    with db.begin() as s:
        return {n: s.execute(text(f"select count(*) from {n}")).scalar_one() for n in names}


def act(client, case_id: str, action: str):
    version = client.get(f"/v1/cases/{case_id}").json()["version"]
    return client.post(f"/v1/cases/{case_id}/actions/{action}", json={"caseVersion": version})


def set_state(db: Database, case_id: str, state: str) -> None:
    with db.begin() as s:
        s.execute(
            text('update "case" set state = :s where case_id = :c'), {"s": state, "c": case_id}
        )


def test_request_accept_close_reopen(settings, migrated_db, tmp_path) -> None:
    client, _, db = client_for(settings, migrated_db, tmp_path)
    cid = extracted_case(client, db, settings)["caseId"]
    set_state(db, cid, "sent")

    asked = act(client, cid, "request-acceptance").json()
    assert (asked["state"], asked["acceptanceRequested"]) == ("sent", True)
    accepted = act(client, cid, "accept").json()
    assert (accepted["state"], accepted["acceptanceRequested"]) == ("accepted", False)
    closed = act(client, cid, "close").json()
    assert closed["state"] == "closed" and closed["closedAt"] and closed["deleteOn"]
    before = closed["contentVersion"]
    reopened = act(client, cid, "reopen").json()
    assert reopened["state"] == "ready-for-checks" and reopened["closedAt"] is None
    assert reopened["contentVersion"] == before + 1
    assert act(client, cid, "accept").status_code == 409


def test_executive_may_only_request_acceptance(settings, migrated_db, tmp_path) -> None:
    owner, ws, db = client_for(settings, migrated_db, tmp_path)
    cid = extracted_case(owner, db, settings)["caseId"]
    set_state(db, cid, "sent")
    exe, _, _ = client_for(settings, db, tmp_path, role="accounts-executive", workspace_id=ws)
    for action in ("accept", "close", "reopen", "resolve-send-delivered"):
        assert act(exe, cid, action).status_code == 403
    assert (
        exe.request("DELETE", f"/v1/cases/{cid}", json={"confirmCaseNumber": "C-0001"}).status_code
        == 403
    )
    assert act(exe, cid, "request-acceptance").status_code == 200


def test_delete_removes_everything_and_keeps_audit_and_record(
    settings, migrated_db, tmp_path
) -> None:
    client, _, db = client_for(settings, migrated_db, tmp_path)
    cid = extracted_case(client, db, settings)["caseId"]
    kept = new_case(client, "PO-200")["caseId"]
    upload = client.post(
        f"/v1/cases/{kept}/documents",
        files=[("files", ("po.pdf", build_pdf(PO_LINES), "application/pdf"))],
        data={"documentType": "po"},
    )
    assert upload.json()["accepted"]
    other_before = rows_for_case(db, kept)
    number = client.get(f"/v1/cases/{cid}").json()["caseNumber"]

    assert (
        client.request("DELETE", f"/v1/cases/{cid}", json={"confirmCaseNumber": "nope"}).status_code
        == 422
    )
    r = client.request("DELETE", f"/v1/cases/{cid}", json={"confirmCaseNumber": number})
    assert r.status_code == 202 and r.json()["deletionStatus"] == "deleting"

    assert client.get(f"/v1/cases/{cid}").status_code == 404
    assert set(rows_for_case(db, cid).values()) == {0}
    assert rows_for_case(db, kept) == other_before
    assert len(list(settings.document_root.glob("*/*.bin"))) == 1  # only the kept case's file
    with db.begin() as s:
        record = s.execute(select(DeletionRecord)).scalar_one()
        assert (record.case_id, record.reason) == (cid, "manual")
        assert s.execute(select(AuditEntry).where(AuditEntry.case_id == cid)).first()


def test_retention_deletes_cases_closed_90_days_ago(settings, migrated_db, tmp_path) -> None:
    world = seed_approval(migrated_db)
    store = LocalEncryptedStore(
        tmp_path / "files", settings.file_key_current, settings.file_key_bytes
    )
    closed_at = utc_now()
    with migrated_db.begin() as s:
        s.execute(
            text("update \"case\" set state = 'closed', closed_at = :t where case_id = :c"),
            {"t": closed_at, "c": world.case_id},
        )

    run_maintenance(migrated_db, store, now=lambda: closed_at + timedelta(days=89))
    assert rows_for_case(migrated_db, world.case_id)["case"] == 1
    run_maintenance(migrated_db, store, now=lambda: closed_at + timedelta(days=90))
    assert set(rows_for_case(migrated_db, world.case_id).values()) == {0}
    assert set(total_rows(migrated_db).values()) == {0}
    with migrated_db.begin() as s:
        record = s.execute(select(DeletionRecord)).scalar_one()
        assert (record.reason, record.deleted_by) == ("automatic", "retention")


@pytest.mark.parametrize(
    ("action", "state", "attempt"),
    [
        ("resolve-send-delivered", "sent", "sent"),
        ("resolve-send-not-sent", "checks-complete", "failed"),
    ],
)
def test_unknown_send_blocks_deletion_until_the_owner_settles_it(
    settings, migrated_db, tmp_path, action: str, state: str, attempt: str
) -> None:
    world = seed_approval(migrated_db)
    send_flow.approve_and_send(
        migrated_db, FailingMail("unknown"), lambda _: None, world.owner, world.good_input()
    )
    with migrated_db.begin() as s:
        email = s.execute(
            text("select email from app_user where user_id = :u"), {"u": world.owner.user_id}
        ).scalar_one()
        s.execute(
            text("update app_user set password_hash = :h where user_id = :u"),
            {"h": sec.hash_password(PASSWORD), "u": world.owner.user_id},
        )
    client = TestClient(create_app(settings, db=migrated_db, mail=FileMailbox(tmp_path / "m")))
    login = client.post(
        "/v1/auth/login",
        json={"email": email, "password": PASSWORD},
        headers={"Origin": "http://localhost:5173"},
    )
    client.headers["X-CSRF-Token"] = login.json()["csrfToken"]
    case = client.get(f"/v1/cases/{world.case_id}").json()
    assert case["sendMarker"] == "unknown" and "resolve-send" in case["allowedActions"]
    refused = client.request(
        "DELETE", f"/v1/cases/{world.case_id}", json={"confirmCaseNumber": case["caseNumber"]}
    )
    assert refused.status_code == 409

    settled = act(client, world.case_id, action).json()
    assert (settled["state"], settled["sendMarker"]) == (state, "none")
    with migrated_db.begin() as s:
        assert s.execute(select(SendAttempt.status)).scalar_one() == attempt


def test_a_pending_send_older_than_ten_minutes_becomes_unknown(
    settings, migrated_db, tmp_path
) -> None:
    world = seed_approval(migrated_db)
    store = LocalEncryptedStore(
        tmp_path / "files", settings.file_key_current, settings.file_key_bytes
    )
    with migrated_db.begin() as s:
        s.execute(
            text(
                "update \"case\" set send_marker = 'pending', send_marker_approval_id = :a, "
                "send_marker_set_at = :t where case_id = :c"
            ),
            {"a": world.approval_id, "t": utc_now(), "c": world.case_id},
        )
    run_maintenance(migrated_db, store, now=lambda: utc_now() + timedelta(minutes=11))
    with migrated_db.begin() as s:
        marker = s.execute(
            text('select send_marker from "case" where case_id = :c'), {"c": world.case_id}
        ).scalar_one()
    assert marker == "unknown"
