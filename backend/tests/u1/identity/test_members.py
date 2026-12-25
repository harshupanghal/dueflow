"""FR1.5 and FR2.3: invite, join, change role and remove, always keeping an Owner."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.delivery.mail import read_mailbox
from app.main import create_app
from tests.u1.apihelp import ORIGIN, PASSWORD, signed_in

pytestmark = pytest.mark.db
NEW = "exec@acme.example.test"


@pytest.fixture()
def owner(settings, migrated_db, tmp_path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client


def _token(tmp_path) -> str:
    return read_mailbox(tmp_path / "mailbox")[-1]["body"].split("token=")[1]


def _join(client: TestClient, token: str, password: str = PASSWORD):
    return client.post(
        "/v1/invites/accept", json={"token": token, "password": password}, headers=ORIGIN
    )


def _login(client: TestClient, email: str = NEW):
    r = client.post("/v1/auth/login", json={"email": email, "password": PASSWORD}, headers=ORIGIN)
    if r.status_code == 200:
        client.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return r


def test_invite_join_change_and_remove(owner, settings, migrated_db, tmp_path) -> None:
    made = owner.post("/v1/invites", json={"email": NEW, "role": "accounts-executive"})
    assert made.status_code == 201, made.text
    again = owner.post("/v1/invites", json={"email": NEW, "role": "owner"})
    assert again.status_code == 422
    first = _token(tmp_path)
    assert owner.post(f"/v1/invites/{made.json()['inviteId']}/resend").status_code == 204

    member = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)
    assert _join(member, first).status_code == 422  # resending replaced the link
    token = _token(tmp_path)
    assert _join(member, token, "short").status_code == 422
    assert _join(member, token).json() == {"email": NEW}
    assert _join(member, token).status_code == 422  # works once

    me = _login(member).json()
    assert me["role"] == "accounts-executive"
    assert me["workspaceId"] == owner.get("/v1/me").json()["workspaceId"]
    assert member.get("/v1/users").status_code == 403
    assert (
        member.post("/v1/invites", json={"email": "x@a.test", "role": "owner"}).status_code == 403
    )

    listed = owner.get("/v1/users").json()
    assert [u["email"] for u in listed["users"]][-1] == NEW and listed["invites"] == []
    user_id = me["userId"]
    assert owner.patch(f"/v1/users/{user_id}", json={"role": "owner"}).status_code == 200
    assert member.get("/v1/users").status_code == 200  # the new role applies at once

    assert owner.delete(f"/v1/users/{user_id}").status_code == 204
    assert member.get("/v1/me").status_code == 401
    assert _login(member).status_code == 401
    assert owner.patch(f"/v1/users/{user_id}", json={"role": "owner"}).status_code == 404

    # Someone removed can be invited back into the same workspace.
    assert owner.post("/v1/invites", json={"email": NEW, "role": "owner"}).status_code == 201
    assert _join(member, _token(tmp_path)).status_code == 200
    assert _login(member).json()["userId"] == user_id


def test_the_last_owner_stays(owner) -> None:
    me = owner.get("/v1/me").json()["userId"]
    assert owner.delete(f"/v1/users/{me}").status_code == 409
    demote = owner.patch(f"/v1/users/{me}", json={"role": "accounts-executive"})
    assert demote.status_code == 409


def test_refusals(owner, settings, migrated_db, tmp_path) -> None:
    signed_in(settings, migrated_db, tmp_path / "other", "taken@else.example.test", name="Else")
    # Being in another workspace is neither a reason to refuse nor something to tell the inviter.
    elsewhere = owner.post(
        "/v1/invites", json={"email": "taken@else.example.test", "role": "owner"}
    )
    assert elsewhere.status_code == 201
    for email in ("owner@acme.example.test", "not-an-address"):
        r = owner.post("/v1/invites", json={"email": email, "role": "owner"})
        assert r.status_code == 422
    assert owner.post("/v1/invites/nope/resend").status_code == 404


def test_an_expired_invite_cannot_be_used(owner, settings, migrated_db, tmp_path) -> None:
    owner.post("/v1/invites", json={"email": NEW, "role": "owner"})
    with migrated_db.begin() as s:
        s.execute(text("update invite set expires_at = now() - interval '1 minute'"))
    assert owner.get("/v1/users").json()["invites"][0]["status"] == "expired"
    assert _join(owner, _token(tmp_path)).status_code == 422
