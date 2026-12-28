"""GST numbers of buyers and vendors, and asking the register about one."""

from __future__ import annotations

import json

import httpx
import pytest

from app.connections import calls
from tests.u1.gst.numbers import BUYER, SELLER

pytestmark = pytest.mark.db
NUMBER, OTHER = SELLER, BUYER
KEY = {"clientId": "CF10abcd", "clientSecret": "cfsk_ma_prod_x"}  # pragma: allowlist secret
FOUND = {
    "reference_id": 1, "GSTIN": NUMBER, "legal_name_of_business": "PRACHI  TEST LTD",
    "gst_in_status": "Active", "valid": True, "message": "GSTIN Exists",
}  # fmt: skip


@pytest.fixture()
def register(monkeypatch):
    """What Cashfree answers next, and what it was asked."""

    class Register:
        status, body, asked = 200, FOUND, []

    found = Register()
    found.asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        found.asked.append(request)
        return httpx.Response(found.status, json=found.body)

    monkeypatch.setattr(calls, "transport", httpx.MockTransport(answer))
    return found


def _buyer(client, number: str | None = NUMBER) -> str:
    buyer = client.post("/v1/buyers", json={"name": "Kaveri"}).json()["buyerId"]
    if number:
        said = client.put(f"/v1/gst-numbers/buyer/{buyer}", json={"gstNumber": number})
        assert said.status_code == 200, said.text
    return buyer


def _gst(client):
    return client.get("/v1/buyers").json()["items"][0]["gst"]


def test_a_number_is_kept_only_when_it_can_be_one(owner):
    buyer = _buyer(owner, None)
    assert _gst(owner) is None
    path = f"/v1/gst-numbers/buyer/{buyer}"
    assert owner.put(path, json={"gstNumber": NUMBER[:-1] + "A"}).status_code == 422
    owner.put(path, json={"gstNumber": NUMBER.lower()})
    assert _gst(owner) == {
        "number": NUMBER, "status": None, "legalName": None, "checkedAt": None,
    }  # fmt: skip
    assert owner.put(path, json={"gstNumber": " "}).json() == {"gst": None}
    assert owner.put("/v1/gst-numbers/buyer/nobody", json={"gstNumber": ""}).status_code == 404
    assert owner.put("/v1/gst-numbers/case/x", json={"gstNumber": ""}).status_code == 422


def test_the_register_is_asked_only_about_the_number_and_its_answer_is_kept(owner, register):
    buyer = _buyer(owner)
    check = f"/v1/gst-numbers/buyer/{buyer}/check"
    assert owner.post(check).status_code == 409  # not connected
    said = owner.post("/v1/connections/gst-check", json=KEY)
    assert said.status_code == 201 and "cfsk" not in said.text
    assert register.asked == []  # a check costs money, so connecting makes none

    gst = owner.post(check).json()["gst"]
    assert (gst["status"], gst["legalName"]) == ("active", "PRACHI TEST LTD")
    [asked] = register.asked
    assert str(asked.url) == "https://api.cashfree.com/verification/gstin"
    assert json.loads(asked.content) == {"GSTIN": NUMBER}
    assert asked.headers["x-client-secret"] == KEY["clientSecret"]

    changed = owner.put(f"/v1/gst-numbers/buyer/{buyer}", json={"gstNumber": OTHER}).json()["gst"]
    assert (changed["number"], changed["status"], changed["checkedAt"]) == (OTHER, None, None)


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({**FOUND, "gst_in_status": "Cancelled"}, "not-active"),
        ({"GSTIN": NUMBER, "message": "GSTIN Doesn't Exist"}, "not-found"),
    ],
)
def test_a_number_that_is_not_in_use_is_said_so(owner, register, body, status):
    buyer = _buyer(owner)
    owner.post("/v1/connections/gst-check", json=KEY)
    register.body = body
    assert owner.post(f"/v1/gst-numbers/buyer/{buyer}/check").json()["gst"]["status"] == status


@pytest.mark.parametrize(
    ("status", "body", "words"),
    [
        (403, {"code": "ip_validation_failed", "message": "their words"}, "Allow its address"),
        (422, {"code": "insufficient_balance", "message": "their words"}, "no balance left"),
        (401, {"message": "their words"}, "did not accept"),
        (200, {**FOUND, "GSTIN": OTHER}, "another GST number"),
    ],
)
def test_a_refusal_changes_nothing(owner, register, status, body, words):
    buyer = _buyer(owner)
    owner.post("/v1/connections/gst-check", json=KEY)
    register.status, register.body = status, body
    said = owner.post(f"/v1/gst-numbers/buyer/{buyer}/check")
    assert said.status_code == 409
    assert words in said.text and "their words" not in said.text
    assert _gst(owner)["status"] is None


def test_test_keys_go_to_the_test_system(owner, register):
    buyer = _buyer(owner)
    made_up = "cfsk_ma_test_x"
    test_key = {**KEY, "clientSecret": made_up}
    [view] = owner.post("/v1/connections/gst-check", json=test_key).json()["connections"]
    assert view["label"] == "the test Cashfree account with the key ending in abcd"
    owner.post(f"/v1/gst-numbers/buyer/{buyer}/check")
    assert register.asked[0].url.host == "sandbox.cashfree.com"


def test_a_check_needs_a_number_and_keys_that_can_be_ones(owner):
    buyer = _buyer(owner, None)
    said = owner.post(f"/v1/gst-numbers/buyer/{buyer}/check")
    assert said.json()["error"]["details"] == {"reason": "no_gst_number"}
    for bad in ({**KEY, "clientId": "a b"}, {**KEY, "clientSecret": " "}):
        assert owner.post("/v1/connections/gst-check", json=bad).status_code == 422
