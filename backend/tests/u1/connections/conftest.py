"""A signed-in Owner on a server that is set up for Zoho Books."""

from __future__ import annotations

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.connections import calls
from tests.u1.apihelp import signed_in
from tests.u1.connections.fake_zoho import FakeZoho


@pytest.fixture()
def zoho_settings(settings):
    return settings.model_copy(
        update={"zoho_client_id": "client-1", "zoho_client_secret": SecretStr("client-secret")}
    )


@pytest.fixture()
def zoho(monkeypatch) -> FakeZoho:
    fake = FakeZoho()
    monkeypatch.setattr(calls, "transport", httpx.MockTransport(fake))
    return fake


@pytest.fixture()
def owner(zoho_settings, migrated_db, tmp_path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, _ = signed_in(zoho_settings, migrated_db, tmp_path, "owner@acme.example.test")
    client.workspace_id = ws_id
    return client
