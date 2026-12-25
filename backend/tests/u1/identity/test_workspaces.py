"""One address in several workspaces: joining, choosing, switching, leaving, and what stays apart."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.delivery.mail import read_mailbox
from app.identity.google import GoogleVerifier
from app.main import create_app
from app.platform.models import AppUser
from tests.u1.apihelp import ORIGIN, PASSWORD, new_case, signed_in
from tests.u1.identity.test_google import CLIENT_ID, FakeGoogle, google
from tests.u1.identity.test_identity import Clock

pytestmark = pytest.mark.db
ME = "asha@example.test"
BOSS = "boss@second.example.test"
OTHER_PASSWORD = "another long password"  # pragma: allowlist secret
Visitor = Callable[[], TestClient]


@pytest.fixture()
def two(settings, migrated_db, tmp_path):
    """Asha owns "First"; the Owner of "Second" invites her as an accounts executive."""
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    asha, first, _ = signed_in(settings, migrated_db, tmp_path, ME, name="First")
    boss, second, _ = signed_in(settings, migrated_db, tmp_path / "b", BOSS, name="Second")
    invited = boss.post("/v1/invites", json={"email": ME, "role": "accounts-executive"})
    assert invited.status_code == 201, invited.text
    return asha, boss, first, second, invited.json()["inviteId"], tmp_path / "b" / "mailbox"


@pytest.fixture()
def visitor(settings, migrated_db) -> Visitor:
    return lambda: TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)


def _token(mailbox) -> str:
    return read_mailbox(mailbox)[-1]["body"].split("token=")[1]


def _as(client: TestClient, response: Any) -> dict[str, Any]:
    assert response.status_code in (200, 201), response.text
    client.headers["X-CSRF-Token"] = response.json()["csrfToken"]
    return response.json()


def _sign_in(client: TestClient, email: str = ME, password: str = PASSWORD) -> Any:
    body = {"email": email, "password": password}
    return client.post("/v1/auth/login", json=body, headers=ORIGIN)


def _accept(client: TestClient, token: str, **more: str) -> Any:
    return client.post("/v1/invites/accept", json={"token": token, **more}, headers=ORIGIN)


def test_the_link_says_what_it_is_for(two, visitor) -> None:
    *_, invite_id, mailbox = two
    anyone = visitor()
    body = {"token": _token(mailbox)}
    seen = anyone.post("/v1/invites/preview", json=body, headers=ORIGIN).json()
    assert seen == {
        "inviteId": invite_id,
        "email": ME,
        "workspaceName": "Second",
        "role": "accounts-executive",
        "hasAccount": True,
    }
    assert (
        anyone.post("/v1/invites/preview", json={"token": "no"}, headers=ORIGIN).status_code == 422
    )


def test_an_account_joins_without_a_new_password_and_has_a_role_in_each(two, visitor) -> None:
    _, _, first, second, _, mailbox = two
    client = visitor()
    # A password sent along by whoever holds the link does not replace the account's own.
    joined = _accept(client, _token(mailbox), password=OTHER_PASSWORD)
    assert joined.json() == {"email": ME}
    assert _sign_in(client, password=OTHER_PASSWORD).status_code == 401
    me = _as(client, _sign_in(client))
    assert me["invitations"] == []
    assert {w["name"]: w["role"] for w in me["workspaces"]} == {
        "First": "owner",
        "Second": "accounts-executive",
    }
    assert me["workspaceId"] == first and me["role"] == "owner"

    there = _as(client, client.post("/v1/workspaces/switch", json={"workspaceId": second}))
    assert (there["workspaceName"], there["role"]) == ("Second", "accounts-executive")
    assert client.get("/v1/users").status_code == 403  # an Owner in First, not here
    # The next sign-in opens the workspace used last.
    assert _sign_in(visitor()).json()["workspaceId"] == second


def test_joining_while_signed_in(two) -> None:
    asha, _, _, second, invite_id, _ = two
    waiting = asha.get("/v1/me").json()["invitations"]
    assert waiting == [
        {"inviteId": invite_id, "workspaceName": "Second", "role": "accounts-executive"}
    ]
    me = _as(asha, asha.post("/v1/workspaces/join", json={"inviteId": invite_id}))
    assert me["workspaceId"] == second and len(me["workspaces"]) == 2
    assert asha.post("/v1/workspaces/join", json={"inviteId": invite_id}).status_code == 422


def test_the_two_workspaces_stay_apart(two) -> None:
    asha, _, first, second, invite_id, _ = two
    case = new_case(asha)["caseId"]
    _as(asha, asha.post("/v1/workspaces/join", json={"inviteId": invite_id}))
    assert asha.get(f"/v1/cases/{case}").status_code == 404
    assert asha.get("/v1/cases").json()["items"] == []
    _as(asha, asha.post("/v1/workspaces/switch", json={"workspaceId": first}))
    assert asha.get(f"/v1/cases/{case}").status_code == 200


def test_switching_ends_the_session_it_came_from(two) -> None:
    asha, _, first, _, invite_id, _ = two
    before = asha.cookies["dueflow_session"]
    csrf = asha.headers["X-CSRF-Token"]
    _as(asha, asha.post("/v1/workspaces/join", json={"inviteId": invite_id}))
    after = asha.cookies["dueflow_session"]
    assert after != before
    # A tab left open on the first workspace cannot write with what it still holds.
    stale = asha.post("/v1/buyers", json={"name": "X"}, headers={"X-CSRF-Token": csrf})
    assert stale.status_code == 403
    asha.cookies.clear()
    asha.cookies.set("dueflow_session", before)
    assert asha.get("/v1/me").status_code == 401


def test_only_ones_own_workspaces_and_invitations(two) -> None:
    asha, boss, first, second, invite_id, _ = two
    not_mine = asha.post("/v1/workspaces/switch", json={"workspaceId": second})
    assert not_mine.status_code == 404
    assert boss.post("/v1/workspaces/switch", json={"workspaceId": first}).status_code == 404
    assert boss.post("/v1/workspaces/join", json={"inviteId": invite_id}).status_code == 422
    asha.headers["X-CSRF-Token"] = "wrong"
    for path, body in (
        ("", {"name": "X"}),
        ("/switch", {"workspaceId": first}),
        ("/join", {"inviteId": invite_id}),
    ):
        assert asha.post(f"/v1/workspaces{path}", json=body).status_code == 403


def test_leaving_one_keeps_the_other(two, visitor) -> None:
    asha, boss, first, second, invite_id, _ = two
    me = _as(asha, asha.post("/v1/workspaces/join", json={"inviteId": invite_id}))
    assert boss.delete(f"/v1/users/{me['userId']}").status_code == 204
    assert asha.get("/v1/me").status_code == 401
    again = _as(asha, _sign_in(asha))
    assert again["workspaceId"] == first and len(again["workspaces"]) == 1
    assert asha.post("/v1/workspaces/switch", json={"workspaceId": second}).status_code == 404


def test_another_workspace_of_ones_own(two) -> None:
    asha, _, first, *_ = two
    assert asha.post("/v1/workspaces", json={"name": "  "}).status_code == 422
    me = _as(asha, asha.post("/v1/workspaces", json={"name": " Third "}))
    assert (me["workspaceName"], me["role"]) == ("Third", "owner") and me["workspaceId"] != first
    for n in range(4):
        _as(asha, asha.post("/v1/workspaces", json={"name": f"More {n}"}))
    assert asha.post("/v1/workspaces", json={"name": "Too many"}).status_code == 429


def test_a_reset_changes_the_password_and_ends_every_session(two, visitor, tmp_path) -> None:
    asha, _, first, _, invite_id, _ = two
    _as(asha, asha.post("/v1/workspaces/join", json={"inviteId": invite_id}))
    # Signed in to First elsewhere, while this client stays in Second.
    elsewhere = visitor()
    _as(elsewhere, _sign_in(elsewhere))
    _as(elsewhere, elsewhere.post("/v1/workspaces/switch", json={"workspaceId": first}))
    asha.post("/v1/auth/password-reset", json={"email": ME}, headers=ORIGIN)
    body = {"token": _token(tmp_path / "mailbox"), "newPassword": OTHER_PASSWORD}
    done = asha.post("/v1/auth/password-reset/confirm", json=body, headers=ORIGIN)
    assert done.status_code == 204
    assert asha.get("/v1/me").status_code == 401 and elsewhere.get("/v1/me").status_code == 401
    assert _sign_in(visitor()).status_code == 401
    assert len(_sign_in(visitor(), password=OTHER_PASSWORD).json()["workspaces"]) == 2


def test_an_invitation_proves_an_address_somebody_else_signed_up_with(
    two, visitor, migrated_db
) -> None:
    _, boss, *_, mailbox = two
    squatted = "ravi@example.test"
    signup = {"email": squatted, "password": OTHER_PASSWORD, "workspaceName": "Not Ravi"}
    client = visitor()
    assert client.post("/v1/auth/signup", json=signup, headers=ORIGIN).status_code == 202
    boss.post("/v1/invites", json={"email": squatted, "role": "accounts-executive"})
    assert _accept(client, _token(mailbox)).status_code == 422  # not an account yet: choose one
    assert _accept(client, _token(mailbox), password=PASSWORD).status_code == 200
    assert _sign_in(client, squatted, OTHER_PASSWORD).status_code == 401
    assert _sign_in(client, squatted).status_code == 200


@pytest.fixture()
def by_google(settings, migrated_db):
    clock = Clock()
    fake = FakeGoogle(clock)
    verifier = GoogleVerifier(CLIENT_ID, transport=httpx.MockTransport(fake))
    app = create_app(settings, db=migrated_db, google=verifier)
    return TestClient(app, raise_server_exceptions=False), fake, clock


def _google(client: TestClient, token: str, **more: str) -> Any:
    return client.post("/v1/auth/google", json={"idToken": token, **more}, headers=ORIGIN)


def test_google_offers_the_invitation_before_a_new_workspace(two, by_google, migrated_db) -> None:
    _, boss, _, second, _, _ = two
    client, fake, _ = by_google
    new = "meena@example.test"
    boss.post("/v1/invites", json={"email": new, "role": "accounts-executive"})
    token = fake.token(email=new, exp=4102444800)
    asked = _google(client, token)
    assert asked.status_code == 422
    details = asked.json()["error"]["details"]
    assert details["reason"] == "no_account" and details["email"] == new
    [invitation] = details["invitations"]
    assert invitation["workspaceName"] == "Second"

    # Somebody else's Google address cannot take it.
    stranger = fake.token(email="stranger@example.test", exp=4102444800)
    assert _google(client, stranger, inviteId=invitation["inviteId"]).status_code == 422
    me = _google(client, token, inviteId=invitation["inviteId"]).json()
    assert me["workspaceId"] == second and me["role"] == "accounts-executive"
    assert [w["name"] for w in me["workspaces"]] == ["Second"]
    with migrated_db.begin() as s:
        assert s.execute(select(AppUser.sign_in_methods).where(AppUser.email == new)).scalar() == [
            "google"
        ]


def test_google_adds_an_invited_workspace_to_an_account(two, by_google) -> None:
    *_, second, invite_id, _ = two
    client, fake, _ = by_google
    me = _google(client, fake.token(email=ME, exp=4102444800), inviteId=invite_id).json()
    assert me["workspaceId"] == second and len(me["workspaces"]) == 2
    assert google(client, fake.token(email=ME, exp=4102444800)).json()["workspaceId"] == second
