"""A slow or blocked mail server must not keep the person waiting: the answer leaves first."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.platform.db import Database
from app.settings import Settings
from tests.u1.apihelp import ORIGIN, PASSWORD, signed_in

pytestmark = pytest.mark.db


class Recorder:
    """Notes the moment an answer is complete and the moment mail is handed to the provider."""

    def __init__(self) -> None:
        self.order: list[str] = []
        self.app: Any = None

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        async def noted(message: Any) -> None:
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body"):
                self.order.append("answered")

        await self.app(scope, receive, noted)

    def send_system_mail(self, *, to: str, template: str, variables: dict[str, str]) -> str:
        self.order.append(template)
        return "id"


def test_sign_up_new_link_and_reset_answer_before_the_mail_goes(
    settings: Settings, migrated_db: Database
) -> None:
    seen = Recorder()
    seen.app = create_app(settings, db=migrated_db, mail=seen)
    client = TestClient(seen)
    address = {"email": "slow-mail@acme.example.test"}
    body = {**address, "password": PASSWORD, "workspaceName": "Acme"}

    assert client.post("/v1/auth/signup", json=body, headers=ORIGIN).status_code == 202
    assert seen.order == ["answered", "verify"]

    seen.order.clear()
    client.post("/v1/auth/verify-email/resend", json=address, headers=ORIGIN)
    assert seen.order == ["answered", "verify"]


def test_reset_account_exists_and_invites_answer_before_the_mail_goes(
    settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    seen = Recorder()
    email = "slow-owner@acme.example.test"
    owner, _, _ = signed_in(settings, migrated_db, tmp_path, email, mail=seen)
    seen.app = owner.app
    client = TestClient(seen, headers=dict(owner.headers), cookies=owner.cookies)

    client.post("/v1/auth/password-reset", json={"email": email}, headers=ORIGIN)
    assert seen.order == ["answered", "reset"]

    seen.order.clear()
    body = {"email": email, "password": PASSWORD, "workspaceName": "Again"}
    client.post("/v1/auth/signup", json=body, headers=ORIGIN)
    assert seen.order == ["answered", "account-exists"]

    seen.order.clear()
    made = client.post("/v1/invites", json={"email": "new@acme.example.test", "role": "owner"})
    assert made.status_code == 201
    assert client.post(f"/v1/invites/{made.json()['inviteId']}/resend").status_code == 204
    assert seen.order == ["answered", "invite", "answered", "invite"]
