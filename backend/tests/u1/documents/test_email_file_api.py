"""A saved email through the API: shown first, added only as chosen."""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path

import pytest
from sqlalchemy import text

from app.platform.db import Database
from app.settings import Settings
from tests.u1.apihelp import build_pdf, signed_in

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    buyer = client.post("/v1/buyers", json={"name": "Globex"}).json()["buyerId"]
    contact = {"name": "Ana", "email": "Ana@globex.example.test"}
    client.post(f"/v1/buyers/{buyer}/contacts", json=contact)
    body = {"buyerId": buyer, "poReference": "PO-1", "invoiceNumber": "INV-1"}
    return client, client.post("/v1/cases", json=body).json()["caseId"]


def _eml(sender: str = "ana@globex.example.test") -> bytes:
    message = EmailMessage()
    message["From"], message["Subject"] = sender, "Your invoice"
    message.set_content("We received 80.")
    for name, data in (("grn.pdf", build_pdf(["GRN"])), ("po.pdf", build_pdf(["PO"]))):
        message.add_attachment(data, maintype="application", subtype="pdf", filename=name)
    message.add_attachment(b"MZ", maintype="application", subtype="exe", filename="run.exe")
    return message.as_bytes()


def _post(client, path: str, eml: bytes, **fields):
    return client.post(path, files={"file": ("mail.eml", eml, "message/rfc822")}, data=fields)


def test_reading_an_email_shows_it_and_keeps_nothing(env) -> None:
    client, case_id = env
    r = _post(client, f"/v1/cases/{case_id}/email-file", _eml())
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["senderIsContact"], body["text"]) == (True, "We received 80.")
    assert [(a["index"], a["name"], a["refused"]) for a in body["attachments"]] == [
        (0, "grn.pdf", None),
        (1, "po.pdf", None),
        (2, "run.exe", "unsupported"),
    ]
    assert client.get(f"/v1/cases/{case_id}/documents").json()["items"] == []
    stranger = _post(client, f"/v1/cases/{case_id}/email-file", _eml("x@elsewhere.example.test"))
    assert stranger.json()["senderIsContact"] is False
    refused = _post(client, f"/v1/cases/{case_id}/email-file", b"not an email")
    assert (refused.status_code, "not a saved email" in refused.text) == (422, True)


def test_only_the_chosen_files_are_added_with_their_type(env) -> None:
    client, case_id = env
    path = f"/v1/cases/{case_id}/email-file/documents"
    r = _post(client, path, _eml(), index=["0", "2"], documentType=["buyer-receipt", "other"])
    assert r.status_code == 207, r.text
    assert [a["name"] for a in r.json()["accepted"]] == ["grn.pdf"]
    assert r.json()["refused"] == [{"name": "run.exe", "reason": "unsupported"}]
    [item] = client.get(f"/v1/cases/{case_id}/documents").json()["items"]
    assert (item["name"], item["documentType"]) == ("grn.pdf", "buyer-receipt")
    original = client.get(f"/v1/documents/{item['documentId']}")
    assert original.content == build_pdf(["GRN"])
    again = _post(client, path, _eml(), index="0", documentType="buyer-receipt")
    assert again.json()["refused"][0]["reason"] == "duplicate"


@pytest.mark.parametrize(
    ("index", "kinds"),
    [
        (["0", "1"], ["po"]),
        (["0", "0"], ["po", "other"]),
        (["9"], ["po"]),
        (["0"], ["buyer-email"]),
    ],
)
def test_a_wrong_choice_is_refused_and_adds_nothing(env, index, kinds) -> None:
    client, case_id = env
    path = f"/v1/cases/{case_id}/email-file/documents"
    assert _post(client, path, _eml(), index=index, documentType=kinds).status_code == 422
    assert client.get(f"/v1/cases/{case_id}/documents").json()["items"] == []


def test_a_case_of_another_workspace_is_not_found(env, settings, migrated_db, tmp_path) -> None:
    _, case_id = env
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    path = f"/v1/cases/{case_id}/email-file"
    assert _post(other, path, _eml()).status_code == 404
    adding = _post(other, f"{path}/documents", _eml(), index="0", documentType="po")
    assert adding.status_code == 404
