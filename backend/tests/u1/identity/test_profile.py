"""A person's name and password, and the name of the workspace."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update

from app.delivery.mail import read_mailbox
from app.main import create_app
from app.platform.models import AppUser
from tests.u1.apihelp import ORIGIN, PASSWORD, signed_in

pytestmark = pytest.mark.db
ME = "asha@example.test"
NEW = "another long password"  # pragma: allowlist secret


@pytest.fixture()
def env(settings, migrated_db, tmp_path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, ME)
    return client, ws_id, db, tmp_path / "mailbox"


def _login(settings, db, password: str):
    client = TestClient(create_app(settings, db=db), raise_server_exceptions=False)
    body = {"email": ME, "password": password}
    return client, client.post("/v1/auth/login", json=body, headers=ORIGIN)


def _change(client, current: str, new: str):
    return client.post("/v1/me/password", json={"currentPassword": current, "newPassword": new})


def test_a_name_goes_along_into_every_workspace(env) -> None:
    client, *_ = env
    assert client.get("/v1/me").json()["name"] is None
    assert client.patch("/v1/me", json={"name": "  Asha   Rao "}).json()["name"] == "Asha Rao"
    second = client.post("/v1/workspaces", json={"name": "Second"}).json()
    assert second["name"] == "Asha Rao"
    client.headers["X-CSRF-Token"] = second["csrfToken"]
    assert client.patch("/v1/me", json={"name": "x" * 81}).status_code == 422
    assert client.patch("/v1/me", json={"name": " "}).json()["name"] is None


def test_the_password_changes_everywhere_and_ends_the_other_sessions(env, settings) -> None:
    client, first, db, _ = env
    second = client.post("/v1/workspaces", json={"name": "Second"}).json()
    client.headers["X-CSRF-Token"] = second["csrfToken"]
    here = client.post("/v1/workspaces/switch", json={"workspaceId": first}).json()
    client.headers["X-CSRF-Token"] = here["csrfToken"]
    with db.begin() as s:  # signed in once per workspace: the other device was in the second
        s.execute(update(AppUser).where(AppUser.workspace_id == first).values(last_used_at=None))
    elsewhere, _ = _login(settings, db, PASSWORD)
    assert elsewhere.get("/v1/me").json()["workspaceName"] == "Second"
    wrong = _change(client, "not the password", NEW)
    assert wrong.status_code == 422  # not 401: that would end the session on the page
    assert wrong.json()["error"]["details"] == {"fields": ["currentPassword"]}
    assert _change(client, PASSWORD, "short").status_code == 422
    assert _change(client, PASSWORD, NEW).status_code == 204
    assert client.get("/v1/me").status_code == 200
    assert elsewhere.get("/v1/me").status_code == 401
    assert _login(settings, db, PASSWORD)[1].status_code == 401
    assert _login(settings, db, NEW)[1].status_code == 200


def test_guessing_the_current_password_is_limited(env) -> None:
    client, *_ = env
    for _ in range(5):
        assert _change(client, "not the password", NEW).status_code == 422
    assert _change(client, PASSWORD, NEW).status_code == 429


def test_someone_who_only_uses_google_gets_a_password_by_mail(env, settings) -> None:
    client, _, db, mailbox = env
    with db.begin() as s:
        s.execute(update(AppUser).values(sign_in_methods=["google"]))
    refused = _change(client, "anything at all", NEW)
    assert refused.status_code == 409
    assert refused.json()["error"]["details"] == {"reason": "no_password"}
    client.post("/v1/auth/password-reset", json={"email": ME}, headers=ORIGIN)
    token = read_mailbox(mailbox)[-1]["body"].split("token=")[1].split()[0]
    body = {"token": token, "newPassword": NEW}
    done = client.post("/v1/auth/password-reset/confirm", json=body, headers=ORIGIN)
    assert done.status_code == 204
    with db.begin() as s:
        assert s.execute(select(AppUser.sign_in_methods)).scalar_one() == ["google", "password"]


def test_renaming_the_workspace_is_for_its_owner(env, settings, tmp_path) -> None:
    client, ws_id, db, _ = env
    me = client.get("/v1/me").json()
    assert set(me["allowedActions"]) == {"manage-workspace", "manage-sources"}
    assert client.patch("/v1/workspace", json={"name": "Acme Gears"}).json()["workspaceName"] == (
        "Acme Gears"
    )
    assert client.patch("/v1/workspace", json={"name": " "}).status_code == 422
    clerk, _, _ = signed_in(
        settings, db, tmp_path, "clerk@acme.example.test", role="accounts-executive",
        workspace_id=ws_id,
    )  # fmt: skip
    assert clerk.get("/v1/me").json()["allowedActions"] == []
    assert clerk.patch("/v1/workspace", json={"name": "Mine"}).status_code == 403
