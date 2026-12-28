"""What the program beside Tally hands in, and what a person does with it, through the API."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from tests.u1.tally.samples import entry, stock, voucher, vouchers

pytestmark = pytest.mark.db
STOCK = stock(("ROD", "120 Kg"), ("BOLT", "0 Nos"))
ORDERS = vouchers(voucher(entry("ROD", "5 Kg")))


def _key(client) -> str:
    said = client.post("/v1/connections/tally")
    assert said.status_code == 201, said.text
    return str(said.json()["key"])


def _send(client, key: str, kind: str, data: bytes):
    """As the program does it: no cookie, no page, only the key."""
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/octet-stream"}
    cookies = dict(client.cookies)
    client.cookies.clear()
    try:
        return client.post(
            f"/v1/tally/{kind}", content=data, headers={**headers, "X-CSRF-Token": ""}
        )
    finally:
        client.cookies.update(cookies)


def test_what_tally_sent_waits_until_a_person_uses_it(owner, migrated_db):
    key = _key(owner)
    assert owner.get("/v1/connections/tally/sent").json() == {"stock": None, "orders": None}
    assert owner.post("/v1/connections/tally/stock").status_code == 409

    assert _send(owner, key, "stock", stock(("OLD", "1 Kg"))).json() == {
        "kind": "stock", "rowCount": 1,
    }  # fmt: skip
    assert _send(owner, key, "stock", STOCK).json()["rowCount"] == 2  # the newer takes its place
    assert _send(owner, key, "orders", ORDERS).status_code == 201
    sent = owner.get("/v1/connections/tally/sent").json()
    assert (sent["stock"]["rowCount"], sent["orders"]["rowCount"]) == (2, 1)
    assert owner.get("/v1/signals").json()["stock"] is None
    assert owner.get("/v1/orders").json()["items"] == []
    with migrated_db.begin() as s:
        kept = b"".join(s.execute(text("select data from tally_delivery")).scalars())
        hidden = s.execute(text("select secret from connection")).scalar_one()
    assert b"ROD" not in kept and key.split(".")[1].encode() not in hidden

    assert owner.post("/v1/connections/tally/stock").json() == {"items": 2, "leftOut": 0}
    assert owner.get("/v1/signals").json()["stock"]["fileName"] == "Tally"
    [draft] = owner.post("/v1/connections/tally/orders/drafts").json()["orders"]
    assert (draft["party"], draft["lines"][0]["quantity"]) == ("Zenith", "5")


def test_only_the_newest_key_opens_and_only_for_handing_in(owner):
    old, new = _key(owner), _key(owner)
    for wrong in (old, "", "x", f"{new}x", "none.abc", "a" * 250):
        assert _send(owner, wrong, "stock", STOCK).status_code == 401
    assert _send(owner, new, "stock", STOCK).status_code == 201
    assert "key" not in owner.get("/v1/connections").json()["connections"][0]
    owner.delete("/v1/connections/tally")
    assert _send(owner, new, "stock", STOCK).status_code == 401
    assert owner.get("/v1/connections/tally/sent").json()["stock"] is None


def test_a_deleted_workspace_takes_nothing(owner, migrated_db):
    key = _key(owner)
    with migrated_db.begin() as s:
        s.execute(text("update workspace set closed_at = now()"))
    assert _send(owner, key, "stock", STOCK).status_code == 401


@pytest.mark.parametrize(
    ("kind", "data", "why"),
    [
        ("stock", b"<RESPONSE>Unknown Request</RESPONSE>", "did not answer with its records"),
        ("stock", stock(("ROD", "-5 Kg")), "less than zero"),
        ("orders", STOCK, "No sales orders"),
    ],
)
def test_what_cannot_be_used_is_said_to_the_program(owner, kind, data, why):
    refused = _send(owner, _key(owner), kind, data)
    assert refused.status_code == 422 and why in refused.text
    assert owner.get("/v1/connections/tally/sent").json()[kind] is None


def test_a_key_cannot_flood_the_server(owner, monkeypatch):
    monkeypatch.setattr("app.imports.tally_sent.PER_HOUR", 1)
    key = _key(owner)
    assert _send(owner, key, "stock", STOCK).status_code == 201
    assert _send(owner, key, "stock", STOCK).status_code == 429


def test_the_program_can_be_downloaded(owner):
    said = owner.get("/v1/connections/tally/program")
    assert "dueflow_tally.py" in said.headers["content-disposition"]
    assert b"def main" in said.content
