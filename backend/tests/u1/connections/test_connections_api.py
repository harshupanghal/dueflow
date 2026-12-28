"""Connecting an outside account: who may, what is kept, and what is never shown."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.connections import calls, service, vault
from app.connections.zoho import ZohoBooks
from app.platform.models import AuditEntry, Connection
from tests.u1.apihelp import signed_in
from tests.u1.connections.fake_zoho import connect

pytestmark = pytest.mark.db


def _row(db) -> Connection:
    with db.begin() as s:
        return s.execute(select(Connection)).scalar_one()


def test_an_owner_connects_and_no_key_is_shown_or_kept_in_the_open(owner, zoho, migrated_db):
    before = owner.get("/v1/connections").json()
    assert before["connections"] == [] and "zoho" in before["available"]

    said = connect(owner)

    assert said.status_code == 201, said.text
    [view] = said.json()["connections"]
    assert (view["kind"], view["label"], view["lastProblem"]) == ("zoho", "Vayuna Test Works", None)
    assert "lasting-1" not in said.text and "short-1" not in said.text
    row = _row(migrated_db)
    assert b"lasting-1" not in row.secret
    form = zoho.forms()[0]
    assert form["redirect_uri"] == "http://localhost:5173/connect/zoho"
    assert form["client_secret"] == "client-secret"  # pragma: allowlist secret
    with migrated_db.begin() as s:
        actions = [e.action for e in s.execute(select(AuditEntry)).scalars()]
    assert "connection-added" in actions


def test_the_sign_in_page_asks_only_to_read(owner):
    url = httpx.URL(owner.post("/v1/connections/zoho/sign-in").json()["url"])
    assert url.host == "accounts.zoho.in"
    assert all(s.endswith(".READ") for s in url.params["scope"].split(","))


def test_an_answer_started_by_someone_else_is_refused(
    owner, zoho, zoho_settings, migrated_db, tmp_path
):
    other, _, _ = signed_in(zoho_settings, migrated_db, tmp_path, "o@other.example.test", "Other")
    url = httpx.URL(other.post("/v1/connections/zoho/sign-in").json()["url"])
    for state in (url.params["state"], "x", "99999999999.abc", "१.abc"):
        body = {"code": "code-1", "state": state}
        assert owner.post("/v1/connections/zoho", json=body).status_code == 422
    assert zoho.asked == []


def test_an_old_answer_is_refused(owner, zoho):
    owner.app.state.clock = lambda: datetime.now(UTC) - timedelta(hours=1)
    url = httpx.URL(owner.post("/v1/connections/zoho/sign-in").json()["url"])
    owner.app.state.clock = lambda: datetime.now(UTC)
    body = {"code": "code-1", "state": url.params["state"]}
    assert owner.post("/v1/connections/zoho", json=body).status_code == 422


def test_only_listed_zoho_addresses_are_ever_used(owner, zoho):
    assert connect(owner, "evil.example").status_code == 422
    assert connect(owner, "us").status_code == 201
    assert {r.url.host for r in zoho.asked} == {"accounts.zoho.com", "www.zohoapis.com"}


@pytest.mark.parametrize(
    "answer", [{"error": "invalid_code"}, {"access_token": "short-1", "expires_in": 3600}]
)
def test_a_sign_in_zoho_did_not_finish_keeps_nothing(owner, zoho, answer):
    zoho.sign_in = answer
    assert connect(owner).status_code == 409
    assert owner.get("/v1/connections").json()["connections"] == []


def test_an_account_without_a_company_is_not_kept(owner, zoho):
    zoho.organisations = []
    assert connect(owner).status_code == 409
    assert zoho.asked[-1].url.path.endswith("/revoke")


def test_members_cannot_connect_or_remove(owner, zoho, zoho_settings, migrated_db, tmp_path):
    connect(owner)
    member, _, _ = signed_in(
        zoho_settings, migrated_db, tmp_path, "m@acme.example.test",
        role="accounts-executive", workspace_id=owner.workspace_id,
    )  # fmt: skip
    assert member.post("/v1/connections/zoho/sign-in").status_code == 403
    assert member.delete("/v1/connections/zoho").status_code == 403
    assert member.get("/v1/connections/zoho/organisations").status_code == 403
    body = {"organisationId": "12"}
    assert member.put("/v1/connections/zoho/organisation", json=body).status_code == 403
    assert member.get("/v1/connections").json()["connections"][0]["kind"] == "zoho"


def test_another_company_of_the_same_account_can_be_chosen(owner, zoho):
    connect(owner)
    found = owner.get("/v1/connections/zoho/organisations").json()["companies"]
    assert [c["name"] for c in found] == ["Vayuna Test Works", "Second Company"]
    path = "/v1/connections/zoho/organisation"
    assert owner.put(path, json={"organisationId": "99"}).status_code == 422
    said = owner.put(path, json={"organisationId": "12"}).json()
    assert said["connections"][0]["label"] == "Second Company"
    owner.get("/v1/connections/zoho/orders")
    assert zoho.asked[-1].url.params["organization_id"] == "12"


def test_removing_it_tells_zoho_and_forgets_the_keys(owner, zoho, migrated_db):
    connect(owner)
    said = owner.delete("/v1/connections/zoho").json()
    assert said["connections"] == []
    assert zoho.asked[-1].url.params["token"] == "lasting-1"
    assert owner.delete("/v1/connections/zoho").status_code == 409
    assert owner.get("/v1/connections/zoho/orders").json()["error"]["details"] == {
        "reason": "not_connected"
    }


def test_a_new_short_key_is_asked_for_only_when_the_old_one_ran_out(owner, zoho):
    zoho.sign_in["expires_in"] = 600
    connect(owner)
    owner.get("/v1/connections/zoho/orders")
    assert len(zoho.forms()) == 1
    owner.app.state.clock = lambda: datetime.now(UTC) + timedelta(minutes=20)
    zoho.sign_in = {"access_token": "short-2", "expires_in": 3600}
    for _ in range(2):
        assert owner.get("/v1/connections/zoho/orders").status_code == 200
    assert [f["grant_type"] for f in zoho.forms()] == ["authorization_code", "refresh_token"]
    assert zoho.asked[-1].headers["authorization"] == "Zoho-oauthtoken short-2"


@pytest.mark.parametrize(
    ("status", "words"), [(401, "connect it again"), (429, "no more"), (500, "error")]
)
def test_a_refusal_is_said_in_our_words_and_remembered(owner, zoho, status, words):
    connect(owner)
    zoho.status = status
    said = owner.get("/v1/connections/zoho/orders")
    assert said.status_code == 409
    assert words in said.json()["error"]["message"]
    assert "secret words" not in said.text
    assert words in owner.get("/v1/connections").json()["connections"][0]["lastProblem"]
    zoho.status = 200
    owner.get("/v1/connections/zoho/orders")
    assert owner.get("/v1/connections").json()["connections"][0]["lastProblem"] is None


def test_uses_are_limited_by_the_hour(owner, zoho, monkeypatch):
    connect(owner)
    monkeypatch.setattr(service, "USES_PER_HOUR", 1)
    assert owner.get("/v1/connections/zoho/orders").status_code == 200
    assert owner.get("/v1/connections/zoho/orders").status_code == 429


def test_a_server_without_the_setting_does_not_offer_zoho(settings, migrated_db, tmp_path):
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "o@bare.example.test", "Bare")
    assert client.get("/v1/connections").json()["available"] == [
        "razorpay",
        "gst-check",
        "mailbox",
        "tally",
    ]
    assert client.post("/v1/connections/zoho/sign-in").status_code == 409


def test_a_secret_copied_to_another_record_does_not_open(settings):
    sealed = vault.seal(settings, "ws-1", "c-1", {"key": "value"})
    assert vault.unseal(settings, "ws-1", "c-1", sealed) == {"key": "value"}
    with pytest.raises(vault.VaultError):
        vault.unseal(settings, "ws-2", "c-1", sealed)


def test_keys_that_no_longer_open_can_still_be_removed(owner, zoho, migrated_db):
    connect(owner)
    with migrated_db.begin() as s:
        s.execute(select(Connection)).scalar_one().secret = b"damaged" * 5
    assert owner.delete("/v1/connections/zoho").status_code == 200


def _answers(monkeypatch, handler) -> None:
    monkeypatch.setattr(calls, "transport", httpx.MockTransport(handler))


def test_answers_that_make_no_sense_are_refused(monkeypatch):
    books = ZohoBooks("in", "short", "11")
    for body in (b"not json", b"[1]", b'{"items": 5}', b'{"items": [], "page_context": 5}'):
        _answers(monkeypatch, lambda _r, body=body: httpx.Response(200, content=body))
        with pytest.raises(calls.ProviderError):
            books.page("/items", "items", 1)
    with pytest.raises(calls.ProviderError):
        books.get("/items", "item")


def test_a_provider_out_of_reach_or_too_talkative_is_a_plain_refusal(monkeypatch):
    def down(_request):
        raise httpx.ConnectError("no route")

    _answers(monkeypatch, down)
    with pytest.raises(calls.ProviderError, match="could not be reached"):
        calls.fetch("Zoho Books", "GET", "https://www.zohoapis.in/x")
    monkeypatch.setattr(calls, "MAX_BYTES", 10)
    _answers(monkeypatch, lambda _r: httpx.Response(200, content=b"x" * 11))
    with pytest.raises(calls.ProviderError, match="10 MB"):
        calls.fetch("Zoho Books", "GET", "https://www.zohoapis.in/x")


def test_another_address_is_never_followed(monkeypatch):
    _answers(monkeypatch, lambda _r: httpx.Response(302, headers={"location": "http://10.0.0.1"}))
    with pytest.raises(calls.ProviderError):
        calls.fetch("Zoho Books", "GET", "https://www.zohoapis.in/x")
