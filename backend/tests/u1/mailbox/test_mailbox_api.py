"""The connected mailbox, seen from one case, through the API."""

from __future__ import annotations

import socket
import ssl
from datetime import date

import pytest

from app.connections.calls import ProviderError
from app.mailbox import imap
from tests.u1.mailbox.fake_imap import FakeImap, letter

pytestmark = pytest.mark.db
ANA = "ana@kaveri.example.test"
BOX = {
    "host": "IMAP.example.com",
    "address": "Office@acme.example.test",
    "password": "app-pass",  # pragma: allowlist secret
}


@pytest.fixture()
def server(monkeypatch):
    fake = FakeImap()
    monkeypatch.setattr(imap, "open_socket", fake.open_socket)
    yield fake
    fake.close()


@pytest.fixture()
def case(owner, server) -> str:
    buyer = owner.post("/v1/buyers", json={"name": "Kaveri"}).json()["buyerId"]
    owner.post(f"/v1/buyers/{buyer}/contacts", json={"name": "Ana", "email": ANA})
    body = {"buyerId": buyer, "poReference": "PO-1"}
    return str(owner.post("/v1/cases", json=body).json()["caseId"])


def _connect(client):
    said = client.post("/v1/connections/mailbox", json=BOX)
    assert said.status_code == 201, said.text
    return said


def test_a_mailbox_is_kept_only_when_it_opens(owner, server):
    said = _connect(owner)
    [view] = said.json()["connections"]
    assert (view["kind"], view["label"]) == ("mailbox", "office@acme.example.test")
    assert server.host == "imap.example.com"
    assert "app-pass" not in said.text
    owner.delete("/v1/connections/mailbox")

    wrong = owner.post("/v1/connections/mailbox", json={**BOX, "password": "other"})
    assert wrong.status_code == 422 and "did not accept" in wrong.text
    for bad in (
        {**BOX, "host": "imap example"}, {**BOX, "host": "127.0.0.1"}, {**BOX, "host": "mail"},
        {**BOX, "address": "office"}, *({**BOX, "password": typed} for typed in ("a\nb", "пароль")),
    ):  # fmt: skip
        assert owner.post("/v1/connections/mailbox", json=bad).status_code == 422
    assert owner.get("/v1/connections").json()["connections"] == []


def test_only_messages_of_the_buyers_contacts_are_listed_and_nothing_is_changed(
    owner, server, case
):
    _connect(owner)
    server.letters = {
        3: letter(f"Ana Rao <{ANA}>", "First"),
        7: letter(ANA, "Second"),
        8: letter(f"mari{ANA}", "From somebody else"),
        9: letter("boss@acme.example.test", "Private"),
    }
    server.sizes = {7: 11 * 1024 * 1024}
    found = owner.get(f"/v1/cases/{case}/mailbox").json()
    assert found["hasContacts"] is True
    assert [(m["messageId"], m["subject"], m["tooLarge"]) for m in found["messages"]] == [
        (7, "Second", True), (3, "First", False),
    ]  # fmt: skip
    assert "Private" not in str(found)
    assert any(c.startswith("EXAMINE") for c in server.heard)
    assert not any("STORE" in c or c.startswith("SELECT") for c in server.heard)
    assert all("BODY.PEEK" in c for c in server.heard if "FETCH" in c)


def test_a_message_is_opened_only_when_a_contact_of_the_buyer_sent_it(owner, server, case):
    _connect(owner)
    server.letters = {3: letter(ANA), 9: letter("boss@acme.example.test", "Private")}
    whole = owner.get(f"/v1/cases/{case}/mailbox/3")
    assert whole.content == server.letters[3]
    assert whole.headers["cache-control"] == "no-store"
    shown = owner.post(f"/v1/cases/{case}/email-file", files={"file": ("m.eml", whole.content)})
    assert (shown.json()["text"], shown.json()["senderIsContact"]) == ("We received 90.", True)

    for number in (9, 55):
        assert owner.get(f"/v1/cases/{case}/mailbox/{number}").status_code == 404
    assert owner.get(f"/v1/cases/{case}/mailbox/0").status_code == 422
    assert owner.get("/v1/cases/none/mailbox/3").status_code == 404
    server.sizes = {3: 11 * 1024 * 1024}
    assert "10 MB" in owner.get(f"/v1/cases/{case}/mailbox/3").json()["error"]["message"]


def test_without_a_contact_or_a_message_there_is_nothing(owner, server, case):
    assert owner.get(f"/v1/cases/{case}/mailbox").status_code == 409  # not connected
    _connect(owner)
    assert owner.get(f"/v1/cases/{case}/mailbox").json()["messages"] == []
    buyer = owner.post("/v1/buyers", json={"name": "Nobody"}).json()["buyerId"]
    body = {"buyerId": buyer, "poReference": "PO-2"}
    other = owner.post("/v1/cases", json=body).json()["caseId"]
    asked = len(server.heard)
    assert owner.get(f"/v1/cases/{other}/mailbox").json() == {"messages": [], "hasContacts": False}
    assert len(server.heard) == asked


@pytest.mark.parametrize(
    ("command", "said"),
    [
        ("UID FETCH", b"* 1 FETCH (UID 3 RFC822.SIZE 9 BODY[HEADER] {99999999999}\r\n"),
        ("UID FETCH", b"* 1 FETCH (BODY[HEADER] {2}\r\nab)\r\nTAG OK done\r\n"),
        ("UID SEARCH", b"TAG NO busy\r\n"),
        ("EXAMINE", b"TAG BAD what\r\n"),
        ("LOGIN", b"* BYE full\r\n"),
    ],
)
def test_a_server_that_answers_oddly_is_not_followed(owner, server, case, command, said):
    _connect(owner)
    server.letters, server.says = {3: letter(ANA)}, {command: said}
    refused = owner.get(f"/v1/cases/{case}/mailbox")
    assert refused.status_code == 409, refused.text
    assert owner.get("/v1/connections").json()["connections"][0]["lastProblem"]


def test_a_server_that_does_not_end_is_cut_off(owner, server, case, monkeypatch):
    _connect(owner)
    monkeypatch.setattr(imap, "AT_MOST", 0.3)
    server.says = {"UID SEARCH": b"* SEARCH 1"}
    assert owner.get(f"/v1/cases/{case}/mailbox").status_code == 409


def test_an_odd_header_and_an_odd_contact_are_left_out(server):
    server.letters = {3: letter(ANA)}
    senders = ['x"y@z.test', ANA]
    found = imap.newest_from("h", "a", server.secret, senders, date(2026, 12, 1), 5)
    assert [f.uid for f in found] == [3]
    assert not any('x"y' in c for c in server.heard)
    assert "SINCE 01-Dec-2026" in str(server.heard)


def test_a_private_address_is_never_opened(monkeypatch):
    monkeypatch.setattr("app.sources.fetch.resolve", lambda host: ["10.0.0.5"])
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("connected"))
    with pytest.raises(ProviderError, match="not found on the internet"):
        imap.open_socket("imap.example.com", 1)


def test_the_checked_address_is_used_and_the_name_has_to_be_proven(monkeypatch):
    opened = []

    class Plain:
        def close(self) -> None:
            opened.append("closed")

    class Context:
        def wrap_socket(self, plain, server_hostname):
            opened.append(server_hostname)
            raise ssl.SSLCertVerificationError("another name")

    def create(address, timeout):
        opened.append(address)
        return Plain()

    monkeypatch.setattr("app.sources.fetch.resolve", lambda host: ["93.184.216.34"])
    monkeypatch.setattr(socket, "create_connection", create)
    monkeypatch.setattr(ssl, "create_default_context", Context)
    with pytest.raises(ssl.SSLError):
        imap.open_socket("imap.example.com", 1)
    assert opened == [("93.184.216.34", 993), "imap.example.com", "closed"]
