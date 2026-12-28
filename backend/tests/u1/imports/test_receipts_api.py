"""Receipts from a connected account, through the API."""

from __future__ import annotations

import base64
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy.exc import IntegrityError

from app.connections import calls, razorpay
from app.imports import receipts
from tests.u1.apihelp import ORIGIN, PASSWORD
from tests.u1.connections.fake_zoho import connect

pytestmark = pytest.mark.db
KEY = {"keyId": "rzp_test_abcDEF123456", "keySecret": "s3cret"}  # pragma: allowlist secret


class FakeRazorpay:
    def __init__(self) -> None:
        self.items: list[object] = []
        self.asked: list[httpx.Request] = []
        self.status = 200
        self.body: object = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        assert (request.method, request.url.host) == ("GET", "api.razorpay.com")
        if self.status != 200:
            return httpx.Response(self.status, json={"error": {"description": "their words"}})
        first, size = int(request.url.params["skip"]), int(request.url.params["count"])
        body = self.body or {"items": self.items[first : first + size]}
        return httpx.Response(200, json=body)


@pytest.fixture()
def bank(owner):
    """The same Owner, signed in again on a server whose day is 28 December 2026."""
    owner.app.state.clock = lambda: datetime(2026, 12, 28, 6, tzinfo=UTC)
    body = {"email": "owner@acme.example.test", "password": PASSWORD}
    said = owner.post("/v1/auth/login", json=body, headers=ORIGIN)
    owner.headers["X-CSRF-Token"] = said.json()["csrfToken"]
    return owner


@pytest.fixture()
def fake(owner, monkeypatch) -> FakeRazorpay:
    found = FakeRazorpay()
    monkeypatch.setattr(calls, "transport", httpx.MockTransport(found))
    return found


def _payment(number: int, **over) -> dict[str, object]:
    return {
        "entity_id": f"pay_{number}", "type": "payment", "amount": 118000, "currency": "INR",
        "created_at": 1796495400, "order_receipt": f"INV-{number}", **over,
    }  # fmt: skip


def test_a_key_is_kept_only_when_razorpay_takes_it(owner, fake):
    said = owner.post("/v1/connections/razorpay", json=KEY)
    assert said.status_code == 201, said.text
    [view] = said.json()["connections"]
    assert view["label"] == "the test account with the key ending in 3456"
    assert "s3cret" not in said.text
    sent = fake.asked[0].headers["authorization"].removeprefix("Basic ")
    assert base64.b64decode(sent) == b"rzp_test_abcDEF123456:s3cret"
    owner.delete("/v1/connections/razorpay")

    fake.status = 401
    refused = owner.post("/v1/connections/razorpay", json=KEY)
    assert refused.status_code == 422 and "their words" not in refused.text
    fake.status = 500
    assert owner.post("/v1/connections/razorpay", json=KEY).status_code == 409
    bad = {**KEY, "keyId": "https://evil.example"}
    assert owner.post("/v1/connections/razorpay", json=bad).status_code == 422
    assert owner.get("/v1/connections").json()["connections"] == []


def test_a_month_is_shown_chosen_from_and_added_once(owner, fake):
    owner.post("/v1/connections/razorpay", json=KEY)
    fake.items = [
        _payment(1), _payment(2, amount=5000), _payment(3, type="refund"),
        _payment(4, type="adjustment"), "nonsense",
    ]  # fmt: skip
    path = "/v1/connections/razorpay/receipts"
    month = owner.get(path, params={"month": "2026-12"}).json()
    assert [r["state"] for r in month["receipts"]] == ["new"] * 3
    assert (month["leftOut"], month["complete"]) == (2, True)

    body = {"month": "2026-12", "receiptIds": ["razorpay:pay_1", "razorpay:pay_9"]}
    added = owner.post(path, json=body)
    assert added.status_code == 201, added.text
    assert added.json()["rowCount"] == 1
    statement = owner.get(f"/v1/payments/statements/{added.json()['statementId']}").json()
    assert statement["originalName"] == "Razorpay, December 2026"
    [row] = statement["transactions"]
    assert (row["amount"], row["reference"]) == ("1180.00", "INV-1, pay_1")

    assert owner.post(path, json=body).json()["error"]["details"] == {"reason": "duplicate"}
    states = [r["state"] for r in owner.get(path, params={"month": "2026-12"}).json()["receipts"]]
    assert states == ["added", "new", "new"]


def test_a_receipt_of_a_bank_statement_is_marked_as_maybe_the_same(owner, fake):
    csv = b"Date,Debit,Credit,Narration\n2026-12-08,,1180.00,UPI\n"
    owner.post("/v1/payments/statements", files={"file": ("bank.csv", csv, "text/csv")})
    owner.post("/v1/connections/razorpay", json=KEY)
    fake.items = [_payment(1)]
    path = "/v1/connections/razorpay/receipts"
    [found] = owner.get(path, params={"month": "2026-12"}).json()["receipts"]
    assert found["state"] == "maybe"


def test_a_long_month_is_read_page_by_page_up_to_a_limit(owner, fake, monkeypatch):
    monkeypatch.setattr(razorpay, "PAGE", 2)
    monkeypatch.setattr(razorpay, "PAGES", 2)
    owner.post("/v1/connections/razorpay", json=KEY)
    fake.items = [_payment(n) for n in range(5)]
    month = owner.get("/v1/connections/razorpay/receipts", params={"month": "2026-11"}).json()
    assert (len(month["receipts"]), month["complete"]) == (4, False)


def test_an_answer_without_a_list_is_refused(owner, fake):
    fake.body = {"items": "none"}
    assert owner.post("/v1/connections/razorpay", json=KEY).status_code == 409


@pytest.mark.parametrize("month", ["2027-01", "2026-13", "December", "2026-1"])
def test_only_a_month_up_to_this_one_can_be_asked_for(bank, zoho, month):
    connect(bank)
    asked = len(zoho.asked)
    said = bank.get("/v1/connections/zoho/receipts", params={"month": month})
    assert said.status_code == 422
    assert len(zoho.asked) == asked


def test_zoho_payments_find_their_case_by_the_invoice_number(bank, zoho):
    connect(bank)
    buyer = bank.post("/v1/buyers", json={"name": "Kaveri"}).json()["buyerId"]
    case = {"buyerId": buyer, "poReference": "PO-1", "invoiceNumber": "INV-9"}
    bank.post("/v1/cases", json=case)
    row = {"payment_id": "1", "date": "2026-12-05", "amount": 500, "invoice_numbers": "INV-9"}
    zoho.lists["customerpayments"] = [row, {**row, "payment_id": "2", "date": "2026-11-30"}]
    path = "/v1/connections/zoho/receipts"
    month = bank.get(path, params={"month": "2026-12"}).json()
    assert [r["receiptId"] for r in month["receipts"]] == ["zoho:1"]
    added = bank.post(path, json={"month": "2026-12", "receiptIds": ["zoho:1"]}).json()
    assert (
        added["counts"]["amount-mismatch"] == 1
    )  # found by its number; the total is not confirmed
    empty = bank.get(path, params={"month": "2026-10"}).json()
    assert (empty["receipts"], empty["complete"]) == ([], True)


def test_two_people_adding_at_once_is_said_as_a_duplicate():
    with pytest.raises(Exception, match="here already"), receipts.refused_twice():
        raise IntegrityError("insert", {}, Exception())
