"""Forgotten password: one link, one use, one hour, and no hint whether an address exists."""

from __future__ import annotations

import json

import pytest
from sqlalchemy import text

from tests.u1.apihelp import ORIGIN, PASSWORD, signed_in

pytestmark = pytest.mark.db
EMAIL = "owner@acme.example.test"
NEW = "another long password"


def test_reset_flow(settings, migrated_db, tmp_path) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, EMAIL)

    def ask(email: str) -> int:
        return client.post(
            "/v1/auth/password-reset", json={"email": email}, headers=ORIGIN
        ).status_code

    def confirm(token: str, password: str = NEW) -> int:
        body = {"token": token, "newPassword": password}
        return client.post("/v1/auth/password-reset/confirm", json=body, headers=ORIGIN).status_code

    def login(password: str) -> int:
        body = {"email": EMAIL, "password": password}
        return client.post("/v1/auth/login", json=body, headers=ORIGIN).status_code

    assert ask("nobody@acme.example.test") == 202
    assert not list((tmp_path / "mailbox").glob("*.json"))
    assert ask(EMAIL) == 202
    (message,) = (tmp_path / "mailbox").glob("*.json")
    token = json.dumps(json.loads(message.read_text())).split("token=")[1].split('"')[0]

    assert confirm(token, "short") == 422
    assert confirm("not-a-token") == 422
    assert confirm(token) == 204
    assert confirm(token) == 422  # used
    assert client.get("/v1/me").status_code == 401  # earlier sessions ended
    assert (login(PASSWORD), login(NEW)) == (401, 200)
    assert [ask(EMAIL) for _ in range(5)][-1] == 429
