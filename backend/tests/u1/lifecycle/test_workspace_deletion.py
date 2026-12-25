"""Deleting a workspace: closed at once, restorable for seven days, then gone and nothing else is."""

from __future__ import annotations

import subprocess
import sys
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.documents.store import LocalEncryptedStore
from app.lifecycle import erase
from app.lifecycle.maintenance import run_maintenance
from app.main import create_app
from app.platform.context import utc_now
from app.platform.models import AuditEntry, Base
from tests.u1.apihelp import ORIGIN, PASSWORD, extracted_case, signed_in

pytestmark = pytest.mark.db
ME, OTHER = "owner@acme.example.test", "boss@second.example.test"
SHARED = {"rule_set", "rate_counter"}  # belong to no workspace


@pytest.fixture()
def env(settings, migrated_db, tmp_path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, ME)
    return client, ws_id, db


def _sign_in(settings, db, email: str = ME) -> tuple[TestClient, dict[str, Any]]:
    client = TestClient(create_app(settings, db=db), raise_server_exceptions=False)
    body = {"email": email, "password": PASSWORD}
    me = client.post("/v1/auth/login", json=body, headers=ORIGIN).json()
    client.headers["X-CSRF-Token"] = me["csrfToken"]
    return client, me


def _store(settings) -> LocalEncryptedStore:
    return LocalEncryptedStore(
        settings.document_root, settings.file_key_current, settings.file_key_bytes
    )


def _delete(client: TestClient, name: str = "Acme") -> Any:
    return client.request("DELETE", "/v1/workspace", json={"confirmName": name})


def _counts(db, ws_id: str) -> dict[str, int]:
    with db.begin() as s:
        return {
            t.name: s.execute(
                select(func.count()).select_from(t).where(erase.belongs(t, ws_id))
            ).scalar_one()
            for t in Base.metadata.sorted_tables
            if t.name not in SHARED
        }


def test_every_table_belongs_to_a_workspace_or_is_shared(env) -> None:
    """Checked in a fresh process: the worker loads fewer modules than the tests do."""
    _, _, db = env
    code = (
        "from app.lifecycle import erase\n"
        "print(*(t.name for t in erase.Base.metadata.sorted_tables"
        " if erase.belongs(t, 'x') is not None))"
    )
    out = subprocess.run(  # noqa: S603 - this interpreter, fixed code
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    with db.begin() as s:
        stored = set(
            s.execute(text("select tablename from pg_tables where schemaname = 'public'")).scalars()
        )
    assert set(out.stdout.split()) == stored - SHARED - {"alembic_version"}


def test_only_the_owner_and_only_with_the_exact_name(env, settings, tmp_path) -> None:
    client, ws_id, db = env
    clerk, _, _ = signed_in(
        settings, db, tmp_path, "clerk@acme.example.test", role="accounts-executive",
        workspace_id=ws_id,
    )  # fmt: skip
    assert _delete(clerk).status_code == 403
    refused = _delete(client, "acme")
    assert refused.status_code == 422
    assert refused.json()["error"]["details"] == {"fields": ["confirmName"]}
    assert clerk.get("/v1/cases").status_code == 200


def test_it_closes_for_everyone_and_an_owner_can_restore_it(env, settings, tmp_path) -> None:
    client, ws_id, db = env
    clerk, _, _ = signed_in(
        settings, db, tmp_path, "clerk@acme.example.test", role="accounts-executive",
        workspace_id=ws_id,
    )  # fmt: skip
    me = _delete(client).json()
    client.headers["X-CSRF-Token"] = me["csrfToken"]
    assert me["erasedAt"] is not None and me["workspaces"][0]["erasedAt"] == me["erasedAt"]
    assert me["workspaces"][0]["mayRestore"] is True
    # The Owner has no other workspace, so they stay signed in, where nothing but this answers.
    closed = client.get("/v1/cases")
    assert closed.status_code == 403
    assert closed.json()["error"]["details"] == {"reason": "workspace_closed"}
    assert client.get("/v1/me").status_code == 200
    assert clerk.get("/v1/me").status_code == 401  # their session ended
    again, seen = _sign_in(settings, db, "clerk@acme.example.test")
    assert seen["erasedAt"] is not None and seen["workspaces"][0]["mayRestore"] is False
    assert (
        again.post("/v1/workspaces/restore", json={"workspaceId": ws_id}).status_code == 403
    )  # not an Owner
    assert client.post("/v1/workspaces/restore", json={"workspaceId": "nope"}).status_code == 404
    back = client.post("/v1/workspaces/restore", json={"workspaceId": ws_id})
    assert back.status_code == 200 and back.json()["erasedAt"] is None
    assert client.get("/v1/cases").status_code == 200
    with db.begin() as s:
        actions = set(s.execute(select(AuditEntry.action)).scalars())
    assert {"workspace-closed", "workspace-restored"} <= actions


def test_the_owner_goes_on_in_another_workspace(env, settings) -> None:
    client, ws_id, db = env
    other = client.post("/v1/workspaces", json={"name": "Second"}).json()
    client.headers["X-CSRF-Token"] = other["csrfToken"]
    me = client.post("/v1/workspaces/switch", json={"workspaceId": ws_id}).json()
    client.headers["X-CSRF-Token"] = me["csrfToken"]
    after = _delete(client).json()
    assert (after["workspaceName"], after["erasedAt"]) == ("Second", None)
    assert [w["name"] for w in after["workspaces"]] == ["Second", "Acme"]
    # Signing in does not lead into the closed one, although it was used last.
    assert _sign_in(settings, db)[1]["workspaceName"] == "Second"


def test_an_invitation_to_it_cannot_be_taken(env, settings, tmp_path) -> None:
    client, _, db = env
    other, _, _ = signed_in(settings, db, tmp_path / "b", OTHER, name="Second")
    invited = client.post("/v1/invites", json={"email": OTHER, "role": "owner"}).json()
    assert len(other.get("/v1/me").json()["invitations"]) == 1
    _delete(client)
    assert other.get("/v1/me").json()["invitations"] == []
    taken = other.post("/v1/workspaces/join", json={"inviteId": invited["inviteId"]})
    assert taken.status_code == 422


def test_after_seven_days_its_rows_and_files_are_gone_and_only_its_own(
    env, settings, tmp_path
) -> None:
    client, ws_id, db = env
    store = _store(settings)
    other, other_id, _ = signed_in(settings, db, tmp_path / "b", OTHER, name="Second")
    for who in (client, other):
        case = extracted_case(who, db, settings)
        for key in ("po.line.L1.quantity", "invoice.line.L1.quantity"):
            body = {"action": "confirm", "valueVersion": 1}
            who.put(f"/v1/cases/{case['caseId']}/values/{key}", json=body)
        assert who.post(f"/v1/cases/{case['caseId']}/checks").status_code in (200, 201)
        who.post("/v1/auth/password-reset", json={"email": ME}, headers=ORIGIN)
        who.post("/v1/invites", json={"email": "new@acme.example.test", "role": "owner"})
        who.post(
            "/v1/signals/stock",
            data={"asOf": "2026-12-01"},
            files={"file": ("s.csv", b"item,unit,qty\nROD,kg,1\n", "text/csv")},
        )
    before, kept = _counts(db, ws_id), _counts(db, other_id)
    for table in ("check_result", "explanation_statement", "stock_row", "password_reset_token"):
        assert before[table] > 0, table
    files = {k for k, _ in store.entries()}
    assert {k.split("/")[0] for k in files} == {ws_id, other_id}
    _delete(client)

    run_maintenance(db, store, now=lambda: utc_now() + timedelta(days=6, hours=23))
    assert _counts(db, ws_id)["case"] == 1
    late = lambda: utc_now() + timedelta(days=7, minutes=1)  # noqa: E731
    run_maintenance(db, store, now=late)
    assert set(_counts(db, ws_id).values()) == {0}
    assert _counts(db, other_id) == kept
    assert {k for k, _ in store.entries()} == {k for k in files if k.startswith(other_id)}
    # The address is free again, and nothing of the old account is left.
    refused = other.post("/v1/auth/login", json={"email": ME, "password": PASSWORD}, headers=ORIGIN)
    assert refused.status_code == 401


def test_a_failure_leaves_it_for_the_next_run(env, settings, monkeypatch) -> None:
    client, ws_id, db = env
    _delete(client)
    late = lambda: utc_now() + timedelta(days=8)  # noqa: E731
    store = _store(settings)

    class Broken:
        def entries(self):
            raise OSError("disk")

    erase.erase_due(db, Broken(), now=late)  # type: ignore[arg-type]
    assert _counts(db, ws_id)["workspace"] == 1
    # Restored between the list being made and its turn coming: nothing is erased.
    with db.begin() as s:
        assert erase._erase(s, store, ws_id, utc_now) is False
    erase.erase_due(db, store, now=late)
    assert _counts(db, ws_id)["workspace"] == 0
