"""Step 11: sign-up, verification, sign-in, sessions, CSRF, rate limits and the AI setting (C1)."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.audit.recorder import entries_for_test
from app.delivery.doubles import FailingMail
from app.delivery.mail import FileMailbox, read_mailbox
from app.identity import security as sec
from app.identity import service as identity
from app.identity.ai_setting import set_ai_processing
from app.main import create_app
from app.platform import rate_limit
from app.platform.db import Database
from app.platform.models import AppUser, Session, VerificationToken, Workspace
from app.settings import Settings

pytestmark = pytest.mark.db

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "correct horse battery"


class Clock:
    def __init__(self) -> None:
        self.t = datetime(2026, 12, 7, 10, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t

    def advance(self, **kw: int) -> None:
        self.t += timedelta(**kw)


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    clock = Clock()
    mailbox = FileMailbox(tmp_path / "mailbox")
    app = create_app(settings, db=migrated_db, clock=clock, mail=mailbox)
    client = TestClient(app, raise_server_exceptions=False)
    with migrated_db.begin() as s:  # a clean slate for rate counters and users between tests
        from sqlalchemy import text

        s.execute(text("truncate workspace, rate_counter cascade"))
    return client, clock, mailbox, migrated_db


def signup(client, email="owner@acme.example.test", password=PASSWORD, name="Acme", headers=ORIGIN):
    return client.post(
        "/v1/auth/signup",
        json={"email": email, "password": password, "workspaceName": name},
        headers=headers,
    )


def verify_from_mailbox(client, mailbox, index=-1):
    mails = read_mailbox(mailbox.root)
    token = re.search(r"token=([\w-]+)", mails[index]["body"]).group(1)
    return client.post("/v1/auth/verify-email", json={"token": token}, headers=ORIGIN), token


def login(client, email="owner@acme.example.test", password=PASSWORD):
    return client.post(
        "/v1/auth/login", json={"email": email, "password": password}, headers=ORIGIN
    )


def active_user(env, email="owner@acme.example.test"):
    client, _, mailbox, _ = env
    assert signup(client, email).status_code == 202
    assert verify_from_mailbox(client, mailbox)[0].status_code == 204


def test_signup_verify_login_me_logout_flow(env) -> None:
    client, _, mailbox, db = env
    r = signup(client)
    assert r.status_code == 202 and r.content == b""
    (mail,) = read_mailbox(mailbox.root)
    assert mail["to"] == "owner@acme.example.test" and "/verify?token=" in mail["body"]
    assert login(client).status_code == 403  # not verified yet
    assert verify_from_mailbox(client, mailbox)[0].status_code == 204
    r = login(client)
    assert r.status_code == 200
    me = r.json()
    assert me["role"] == "owner" and me["aiProcessingEnabled"] is False and me["csrfToken"]
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/v1/me").json()["email"] == "owner@acme.example.test"
    out = client.post("/v1/auth/logout", headers={"X-CSRF-Token": me["csrfToken"]})
    assert out.status_code == 204
    assert client.get("/v1/me").status_code == 401
    with db.begin() as s:
        actions = {
            e.action
            for e in entries_for_test(
                s, s.execute(select(Workspace.workspace_id)).scalars().first()
            )
        }
    assert {"sign-up", "email-verified", "sign-in"} <= actions


def test_password_is_never_stored_in_clear(env) -> None:
    client, _, _, db = env
    signup(client)
    with db.begin() as s:
        user = s.execute(
            select(AppUser).where(AppUser.email == "owner@acme.example.test")
        ).scalar_one()
        assert PASSWORD not in user.password_hash and user.password_hash.startswith("$argon2")


def test_duplicate_signup_answers_the_same_and_tells_only_the_address(env) -> None:
    client, _, mailbox, db = env
    active_user(env)
    again = signup(client)
    assert again.status_code == 202
    sent = read_mailbox(mailbox.root)
    assert len(sent) == 2 and sent[-1]["to"] == "owner@acme.example.test"
    assert "already have" in sent[-1]["body"] and "token=" not in sent[-1]["body"]
    with db.begin() as s:
        assert (
            len(
                s.execute(select(AppUser).where(AppUser.email == "owner@acme.example.test"))
                .scalars()
                .all()
            )
            == 1
        )


@pytest.mark.parametrize(
    ("email", "password", "name", "field"),
    [
        ("not-an-email", PASSWORD, "A", "email"),
        ("a@b.example.test", "short", "A", "password"),
        ("a@b.example.test", PASSWORD, "   ", "workspaceName"),
    ],
)
def test_signup_validation(env, email, password, name, field) -> None:
    r = signup(env[0], email, password, name)
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == [field]


def test_unknown_fields_are_refused(env) -> None:
    r = env[0].post(
        "/v1/auth/signup",
        json={
            "email": "a@b.example.test",
            "password": PASSWORD,
            "workspaceName": "A",
            "role": "owner",
        },
        headers=ORIGIN,
    )
    assert r.status_code == 422


def test_pre_session_routes_require_the_origin(env) -> None:
    client = env[0]
    assert signup(client, headers={}).status_code == 403
    assert signup(client, headers={"Origin": "https://evil.example.test"}).status_code == 403
    assert (
        client.post(
            "/v1/auth/login", json={"email": "a@b.example.test", "password": PASSWORD}
        ).status_code
        == 403
    )


def test_signup_is_rate_limited_per_source(env) -> None:
    client = env[0]
    codes = [signup(client, f"u{i}@acme.example.test").status_code for i in range(7)]
    assert codes[:5] == [202] * 5 and codes[5:] == [429, 429]
    assert client.post(
        "/v1/auth/signup",
        json={"email": "z@x.example.test", "password": PASSWORD, "workspaceName": "A"},
        headers=ORIGIN,
    ).headers["Retry-After"]


def test_verification_token_works_once_and_expires(env) -> None:
    client, clock, mailbox, _ = env
    signup(client)
    ok, token = verify_from_mailbox(client, mailbox)
    assert ok.status_code == 204
    again = client.post("/v1/auth/verify-email", json={"token": token}, headers=ORIGIN)
    assert again.status_code == 422
    signup(client, "second@acme.example.test")
    clock.advance(hours=25)
    late, _ = verify_from_mailbox(client, mailbox)
    assert late.status_code == 422
    assert (
        client.post("/v1/auth/verify-email", json={"token": "nonsense"}, headers=ORIGIN).status_code
        == 422
    )


def test_wrong_password_and_unknown_address_look_the_same(env) -> None:
    client = env[0]
    active_user(env)
    wrong = login(client, password="wrong password here")
    unknown = login(client, email="nobody@acme.example.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_sixth_failed_attempt_is_refused_even_with_the_right_password(env) -> None:
    client, clock, _, _ = env
    active_user(env)
    for _ in range(5):
        assert login(client, password="wrong password here").status_code == 401
    assert login(client).status_code == 429
    clock.advance(minutes=16)
    assert login(client).status_code == 200


def test_sign_in_source_limit(env) -> None:
    client = env[0]
    codes = [login(client, email=f"n{i}@acme.example.test").status_code for i in range(22)]
    assert codes[-1] == 429 and 429 not in codes[:20]


def test_new_sign_in_ends_earlier_sessions(env) -> None:
    client, _, _, db = env
    active_user(env)
    first = login(client)
    first_cookie = client.cookies.get(sec.SESSION_COOKIE)
    other = TestClient(client.app)
    second = login(other)
    assert first.status_code == second.status_code == 200
    client.cookies.set(sec.SESSION_COOKIE, first_cookie)
    assert client.get("/v1/me").status_code == 401
    assert other.get("/v1/me").status_code == 200
    with db.begin() as s:
        assert len(s.execute(select(Session)).scalars().all()) == 1


def test_session_idle_and_absolute_expiry(env) -> None:
    client, clock, _, db = env
    active_user(env)
    login(client)
    clock.advance(minutes=29)
    assert client.get("/v1/me").status_code == 200
    clock.advance(minutes=29)
    assert client.get("/v1/me").status_code == 200
    clock.advance(minutes=31)
    assert client.get("/v1/me").status_code == 401
    login(client)
    for _ in range(25):  # active every 29 minutes: still cut off at 12 hours
        clock.advance(minutes=29)
        if client.get("/v1/me").status_code == 401:
            break
    assert client.get("/v1/me").status_code == 401


def test_touch_is_throttled_to_once_a_minute(env) -> None:
    client, clock, _, db = env
    active_user(env)
    login(client)
    with db.begin() as s:
        first = s.execute(select(Session.last_seen_at)).scalar_one()
    clock.advance(seconds=10)
    client.get("/v1/me")
    with db.begin() as s:
        assert s.execute(select(Session.last_seen_at)).scalar_one() == first
    clock.advance(seconds=61)
    client.get("/v1/me")
    with db.begin() as s:
        assert s.execute(select(Session.last_seen_at)).scalar_one() > first


def test_mutating_routes_need_the_csrf_token(env) -> None:
    client = env[0]
    active_user(env)
    me = login(client).json()
    body = {"enabled": True, "consentNoticeVersion": "v1"}
    assert client.put("/v1/workspace/ai-processing", json=body).status_code == 403
    assert (
        client.put(
            "/v1/workspace/ai-processing", json=body, headers={"X-CSRF-Token": "wrong"}
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/v1/workspace/ai-processing", json=body, headers={"X-CSRF-Token": me["csrfToken"]}
        ).status_code
        == 200
    )


def test_unauthenticated_requests_are_401(env) -> None:
    client = env[0]
    for path in ("/v1/me", "/v1/workspace/ai-processing"):
        assert client.get(path).status_code == 401


def test_ai_processing_consent_flow_and_audit(env) -> None:
    client, _, _, db = env
    active_user(env)
    me = login(client).json()
    h = {"X-CSRF-Token": me["csrfToken"]}
    assert client.get("/v1/workspace/ai-processing").json()["enabled"] is False
    assert (
        client.put("/v1/workspace/ai-processing", json={"enabled": True}, headers=h).status_code
        == 422
    )
    on = client.put(
        "/v1/workspace/ai-processing",
        json={"enabled": True, "consentNoticeVersion": "2026-12"},
        headers=h,
    ).json()
    assert (
        on["enabled"] is True
        and on["consentedBy"] == me["userId"]
        and on["consentNoticeVersion"] == "2026-12"
    )
    off = client.put("/v1/workspace/ai-processing", json={"enabled": False}, headers=h).json()
    assert off["enabled"] is False and off["consentNoticeVersion"] == "2026-12"
    with db.begin() as s:
        ws = s.execute(select(Workspace.workspace_id)).scalars().first()
        assert [e.action for e in entries_for_test(s, ws)].count("ai-processing-changed") == 2


def test_only_an_owner_changes_the_ai_setting(env) -> None:
    client, _, _, db = env
    active_user(env)
    with db.begin() as s:
        s.execute(select(AppUser)).scalars().first().role = "accounts-executive"
    me = login(client).json()
    r = client.put(
        "/v1/workspace/ai-processing",
        json={"enabled": True, "consentNoticeVersion": "v1"},
        headers={"X-CSRF-Token": me["csrfToken"]},
    )
    assert r.status_code == 403
    with db.begin() as s:
        ws = s.execute(select(Workspace.workspace_id)).scalars().first()
        assert "authorization-refused" in [e.action for e in entries_for_test(s, ws)]


def test_service_level_owner_check_for_ai_setting(env) -> None:
    from app.platform.context import WorkspaceContext
    from app.platform.errors import AppError

    db = env[3]
    with pytest.raises(AppError):
        set_ai_processing(
            db,
            WorkspaceContext("w", "u", "accounts-executive", "r"),
            enabled=False,
            consent_notice_version=None,
        )


def test_mail_failure_is_retried_then_swallowed(env, settings, migrated_db) -> None:
    sleeps: list[float] = []
    failing = FailingMail("rejected")
    identity.send_verification_mail(
        failing, "a@b.example.test", "http://x/verify?token=t", sleep=sleeps.append
    )
    assert failing.calls == 3 and sleeps == [0.5, 1.0]


def test_mail_succeeds_after_one_failure() -> None:
    class Flaky:
        calls = 0

        def send_system_mail(self, **_kw):
            self.calls += 1
            if self.calls == 1:
                from app.delivery.mail import MailError

                raise MailError("rejected")
            return "id"

    flaky = Flaky()
    identity.send_verification_mail(flaky, "a@b.example.test", "l", sleep=lambda _s: None)  # type: ignore[arg-type]
    assert flaky.calls == 2


def test_signup_still_answers_202_when_mail_is_down(settings, migrated_db) -> None:
    app = create_app(settings, db=migrated_db, mail=FailingMail("unknown"))
    client = TestClient(app)
    import app.identity.service as svc

    svc_sleep = svc.send_verification_mail
    try:
        svc.send_verification_mail = lambda mail, email, link, **kw: svc_sleep(
            mail, email, link, waits=(0, 0), sleep=lambda _s: None
        )  # type: ignore[assignment]
        assert signup(client, "down@acme.example.test").status_code == 202
    finally:
        svc.send_verification_mail = svc_sleep


def test_session_of_deactivated_user_is_refused(env) -> None:
    client, _, _, db = env
    active_user(env)
    login(client)
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalars().first()
        user.status, user.email_verified_at = "unverified", None
    assert client.get("/v1/me").status_code == 401


def test_security_helpers() -> None:
    assert sec.verify_password(None, "anything") is False
    assert sec.verify_password("not-a-hash", "x") is False
    h = sec.hash_password("a long enough password")
    assert sec.verify_password(h, "a long enough password") and not sec.verify_password(h, "other")
    assert sec.normalise_email("  A@B.Example.Test ") == "a@b.example.test"
    assert not sec.is_valid_email("a" * 250 + "@b.test") and sec.is_valid_email("a@b.test")
    assert sec.tokens_equal("a", "a") and not sec.tokens_equal("a", "b")
    assert sec.csrf_for("s", "r") == sec.csrf_for("s", "r") != sec.csrf_for("s2", "r")


def test_rate_counter_purge_and_blocked_check(env) -> None:
    db = env[3]
    now = Clock()
    rate_limit.hit(db, "k", 60, now)
    assert rate_limit.is_blocked(db, "k", 1, 60, now) and not rate_limit.is_blocked(
        db, "k", 2, 60, now
    )
    with db.begin() as s:
        assert (
            rate_limit.purge_old_windows(s, timedelta(hours=1), lambda: now() + timedelta(hours=3))
            == 1
        )


def test_verification_row_is_hashed(env) -> None:
    client, _, mailbox, db = env
    signup(client)
    token = re.search(r"token=([\w-]+)", read_mailbox(mailbox.root)[0]["body"]).group(1)
    with db.begin() as s:
        row = s.execute(select(VerificationToken)).scalar_one()
        assert row.token_hash != token and row.token_hash == sec.sha256_hex(token)
