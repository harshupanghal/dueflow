"""Google sign-in (FR1.2, ``POST /auth/google``) and a new verification link, on the test database.

Google is never contacted: its key endpoint is an ``httpx.MockTransport`` serving the public half
of a key made here, and ID tokens are signed with the private half exactly as Google signs them.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import httpx
import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.delivery.mail import FileMailbox, read_mailbox
from app.identity.google import GoogleVerifier
from app.main import create_app
from app.platform.db import Database
from app.platform.models import AppUser
from app.settings import Settings
from tests.u1.identity.test_identity import ORIGIN, Clock, login, signup, verify_from_mailbox

pytestmark = pytest.mark.db

CLIENT_ID = "cid.apps.googleusercontent.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _num(value: int) -> str:
    return _b64(value.to_bytes((value.bit_length() + 7) // 8, "big"))


def jwks(*keys: tuple[str, rsa.RSAPrivateKey]) -> dict[str, object]:
    out = []
    for kid, key in keys:
        numbers = key.public_key().public_numbers()
        out.append(
            {"kty": "RSA", "kid": kid, "alg": "RS256", "e": _num(numbers.e), "n": _num(numbers.n)}
        )
    return {"keys": out}


class FakeGoogle:
    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.served = jwks(("k1", KEY))
        self.fetches = 0

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.fetches += 1
        return httpx.Response(200, json=self.served)

    def token(
        self, key: rsa.RSAPrivateKey = KEY, kid: str = "k1", alg: str = "RS256", **claims: object
    ) -> str:
        body = {
            "iss": "https://accounts.google.com",
            "aud": CLIENT_ID,
            "exp": int(self.clock().timestamp()) + 300,
            "email": "owner@acme.example.test",
            "email_verified": True,
            **claims,
        }
        signing_input = f"{_b64(json.dumps({'alg': alg, 'kid': kid}).encode())}.{_b64(json.dumps(body).encode())}"
        signature = key.sign(signing_input.encode(), padding.PKCS1v15(), hashes.SHA256())
        return f"{signing_input}.{_b64(signature)}"


@pytest.fixture()
def genv(settings: Settings, migrated_db: Database, tmp_path: Path):
    clock = Clock()
    fake = FakeGoogle(clock)
    verifier = GoogleVerifier(CLIENT_ID, transport=httpx.MockTransport(fake))
    mailbox = FileMailbox(tmp_path / "mailbox")
    app = create_app(settings, db=migrated_db, clock=clock, mail=mailbox, google=verifier)
    client = TestClient(app, raise_server_exceptions=False)
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    return client, clock, fake, mailbox, migrated_db


def google(client, id_token: str, workspace_name: str | None = None, headers=ORIGIN):
    body: dict[str, str] = {"idToken": id_token}
    if workspace_name is not None:
        body["workspaceName"] = workspace_name
    return client.post("/v1/auth/google", json=body, headers=headers)


def test_not_offered_without_a_client_id(settings, migrated_db) -> None:
    client = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)
    assert google(client, "x.y.z").status_code == 404


def test_sign_up_with_google_creates_an_active_owner_and_signs_in(genv) -> None:
    client, _, fake, _, db = genv
    response = google(client, fake.token(), "Acme Traders")
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "owner@acme.example.test" and body["role"] == "owner"
    assert body["csrfToken"] and "dueflow_session" in response.cookies
    assert client.get("/v1/me").status_code == 200
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalar_one()
        assert user.status == "active" and user.sign_in_methods == ["google"]


def test_no_account_and_no_workspace_name_is_not_signed_up(genv) -> None:
    client, _, fake, _, db = genv
    response = google(client, fake.token())
    assert response.status_code == 422
    assert "Create a workspace" in response.json()["error"]["message"]
    with db.begin() as s:
        assert s.execute(select(AppUser)).first() is None


def test_blank_workspace_name_is_refused(genv) -> None:
    client, _, fake, _, _ = genv
    assert google(client, fake.token(), "   ").status_code == 422


def test_existing_unverified_account_is_verified_and_linked(genv) -> None:
    client, _, fake, _, db = genv
    assert signup(client).status_code == 202  # its verification email may never have arrived
    assert google(client, fake.token()).status_code == 200
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalar_one()
        assert user.status == "active" and user.email_verified_at is not None
        assert user.sign_in_methods == ["google"]
    # Nobody had shown that the address was theirs when that password was set.
    assert login(client).status_code == 401


def test_google_is_added_to_a_verified_account_and_the_password_stays(genv) -> None:
    client, _, fake, _, db = genv
    signup(client)
    with db.begin() as s:
        s.execute(text("update app_user set status = 'active', email_verified_at = now()"))
    assert google(client, fake.token()).status_code == 200
    with db.begin() as s:
        assert s.execute(select(AppUser)).scalar_one().sign_in_methods == ["password", "google"]
    assert login(client).status_code == 200


def test_existing_account_ignores_a_workspace_name(genv) -> None:
    client, _, fake, _, db = genv
    signup(client, name="Acme")
    assert google(client, fake.token(), "Something Else").status_code == 200
    with db.begin() as s:
        assert s.execute(text("select count(*) from workspace")).scalar_one() == 1


def test_removed_member_is_not_let_back_in_but_may_start_their_own(genv) -> None:
    client, _, fake, _, db = genv
    signup(client)
    with db.begin() as s:
        s.execute(text("update app_user set status = 'removed'"))
        old = s.execute(select(AppUser.workspace_id)).scalar_one()
    refused = google(client, fake.token())
    assert refused.status_code == 422
    assert refused.json()["error"]["details"]["reason"] == "no_account"
    assert client.get("/v1/me").status_code == 401
    own = google(client, fake.token(), "Their Own").json()
    assert own["workspaceId"] != old and [w["name"] for w in own["workspaces"]] == ["Their Own"]


@pytest.mark.parametrize(
    "claims",
    [
        {"email_verified": False},
        {"aud": "someone-else"},
        {"iss": "https://evil.example"},
        {"exp": 1},
        {"email": "not-an-address"},
    ],
)
def test_bad_claims_are_refused(genv, claims) -> None:
    client, _, fake, _, _ = genv
    signup(client)
    assert google(client, fake.token(**claims)).status_code == 401
    assert client.get("/v1/me").status_code == 401


def test_forged_signature_algorithm_and_garbage_are_refused(genv) -> None:
    client, _, fake, _, _ = genv
    signup(client)
    assert google(client, fake.token(key=OTHER_KEY)).status_code == 401
    assert google(client, fake.token(alg="none")).status_code == 401
    assert google(client, fake.token(kid="unknown")).status_code == 401
    assert google(client, "not-a-token").status_code == 401


def test_keys_are_cached_and_refreshed_for_a_new_key(genv) -> None:
    client, clock, fake, _, _ = genv
    signup(client)
    google(client, fake.token())
    google(client, fake.token())
    assert fake.fetches == 1
    fake.served = jwks(("k1", KEY), ("k2", OTHER_KEY))  # Google rotated its keys
    assert google(client, fake.token(key=OTHER_KEY, kid="k2")).status_code == 200
    assert fake.fetches == 2
    clock.advance(hours=2)
    google(client, fake.token())
    assert fake.fetches == 3


def test_key_endpoint_failure_is_refused(settings, migrated_db) -> None:
    down = GoogleVerifier(CLIENT_ID, transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    client = TestClient(
        create_app(settings, db=migrated_db, google=down), raise_server_exceptions=False
    )
    assert google(client, FakeGoogle(Clock()).token()).status_code == 401


def test_origin_is_checked(genv) -> None:
    client, _, fake, _, _ = genv
    assert google(client, fake.token(), "Acme", headers={}).status_code == 403


# --- a new verification link ----------------------------------------------------------------


def resend(client, email="owner@acme.example.test"):
    return client.post("/v1/auth/verify-email/resend", json={"email": email}, headers=ORIGIN)


def test_resend_sends_a_new_link_and_ends_the_old_one(genv) -> None:
    client, _, _, mailbox, _ = genv
    signup(client)
    assert resend(client).status_code == 202
    mails = read_mailbox(mailbox.root)
    assert len(mails) == 2 and mails[1]["template"] == "verify"
    first, _ = verify_from_mailbox(client, mailbox, index=0)
    assert first.status_code == 422  # the earlier link no longer works
    second, _ = verify_from_mailbox(client, mailbox, index=1)
    assert second.status_code == 204


def test_resend_answers_the_same_for_unknown_and_verified_addresses(genv) -> None:
    client, _, _, mailbox, _ = genv
    assert resend(client, "nobody@example.test").status_code == 202
    signup(client)
    verify_from_mailbox(client, mailbox)
    assert resend(client).status_code == 202
    assert len(read_mailbox(mailbox.root)) == 1  # only the sign-up mail


def test_resend_is_rate_limited_and_origin_checked(genv) -> None:
    client = genv[0]
    signup(client)
    assert [resend(client).status_code for _ in range(4)] == [202, 202, 202, 429]
    bad = client.post("/v1/auth/verify-email/resend", json={"email": "a@b.test"})
    assert bad.status_code == 403
