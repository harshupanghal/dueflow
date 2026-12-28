"""Bringing records in from Zoho Books, through the API."""

from __future__ import annotations

import pytest

from tests.u1.apihelp import new_case
from tests.u1.connections.fake_zoho import PEOPLE, connect
from tests.u1.gst.numbers import BUYER

pytestmark = pytest.mark.db
BASE = "/v1/connections/zoho"


@pytest.fixture()
def books(owner, zoho):
    assert connect(owner).status_code == 201
    return zoho


def test_orders_are_listed_and_the_chosen_ones_come_with_their_lines(owner, books):
    row = {
        "salesorder_id": "501", "customer_name": "Kaveri Pumps", "salesorder_number": "SO-1",
        "date": "2026-12-01", "status": "partially_invoiced",
    }  # fmt: skip
    books.lists["salesorders"] = [row, {**row, "salesorder_id": "502", "status": "draft"}]
    books.records["salesorders/501"] = {
        **row, "line_items": [{"sku": "ROD-12", "quantity": 40, "unit": "kg"}],
    }  # fmt: skip
    buyer = owner.post("/v1/buyers", json={"name": "kaveri pumps"}).json()

    listed = owner.get(f"{BASE}/orders").json()
    assert [(o["orderId"], o["status"]) for o in listed["orders"]] == [
        ("501", "partially invoiced")
    ]
    assert listed["more"] is False

    [draft] = owner.post(f"{BASE}/orders/drafts", json={"orderIds": ["501", "501"]}).json()[
        "orders"
    ]
    assert draft["buyerId"] == buyer["buyerId"]
    assert draft["lines"] == [{"item": "ROD-12", "unit": "kg", "quantity": "40"}]
    assert (draft["alreadyAdded"], draft["problem"]) == (False, None)


@pytest.mark.parametrize("order_id", ["../contacts/1", "1?accept=pdf", "", "१"])
def test_only_a_number_of_zoho_can_be_asked_for(owner, books, order_id):
    asked = len(books.asked)
    said = owner.post(f"{BASE}/orders/drafts", json={"orderIds": [order_id]})
    assert said.status_code == 422
    assert len(books.asked) == asked


def test_a_record_that_is_gone_is_said(owner, books):
    said = owner.post(f"{BASE}/orders/drafts", json={"orderIds": ["9"]})
    assert "does not have that record" in said.json()["error"]["message"]


def test_stock_becomes_the_newest_count_from_every_page(owner, books):
    books.page_size = 1
    books.lists["items"] = [
        {"name": "Rod", "sku": "ROD-12", "unit": "kg", "stock_on_hand": 12.5},
        {"name": "Bolt", "unit": "nos", "stock_on_hand": 300},
        {"name": "Cutting work"},
    ]
    assert owner.post(f"{BASE}/stock").json() == {"items": 2, "leftOut": 1}
    stock = owner.get("/v1/signals").json()["stock"]
    assert "Zoho Books" in str(stock)


def test_stock_that_cannot_be_used_changes_nothing(owner, books, monkeypatch):
    books.lists["items"] = [{"name": "Rod", "stock_on_hand": -1}]
    assert owner.post(f"{BASE}/stock").status_code == 422
    monkeypatch.setattr("app.imports.zoho.ITEM_PAGES", 1)
    books.page_size = 1
    books.lists["items"] = [{"name": "Rod", "stock_on_hand": 1}, {"name": "B", "stock_on_hand": 1}]
    assert "5,000" in owner.post(f"{BASE}/stock").json()["error"]["message"]


GST = {"Kaveri Pumps": BUYER, "No Mail": f"{BUYER[:14]}Z"}


def _companies(books) -> None:
    for number, kind, name in (("1", "customer", "Kaveri Pumps"), ("2", "customer", "Old Buyer"),
                               ("3", "vendor", "Steel House"), ("4", "customer", "No Mail")):  # fmt: skip
        row = {"contact_id": number, "contact_type": kind, "company_name": name}
        books.lists["contacts"].append(row)
        people = PEOPLE if name == "Kaveri Pumps" else []
        books.records[f"contacts/{number}"] = {
            **row, "contact_persons": people, "gst_no": GST.get(name, ""),
        }  # fmt: skip


def test_customers_become_buyers_once_with_their_main_contact(owner, books):
    _companies(books)
    owner.post("/v1/buyers", json={"name": "OLD buyer"})
    listed = owner.get(f"{BASE}/companies/customer").json()["companies"]
    assert [(c["name"], c["alreadyAdded"]) for c in listed] == [
        ("Kaveri Pumps", False), ("Old Buyer", True), ("No Mail", False),
    ]  # fmt: skip
    body = {"contactIds": ["1", "2", "4"]}
    said = owner.post(f"{BASE}/companies/customer", json=body)
    assert said.json() == {"added": 2, "skipped": ["Old Buyer"]}
    buyers = {b["name"]: b["contacts"] for b in owner.get("/v1/buyers").json()["items"]}
    [contact] = buyers["Kaveri Pumps"]
    assert (contact["name"], contact["email"]) == ("Asha Rao", "asha@kaveri.example.test")
    assert buyers["No Mail"] == []
    gst = {b["name"]: b["gst"] for b in owner.get("/v1/buyers").json()["items"]}
    assert gst["Kaveri Pumps"]["number"] == GST["Kaveri Pumps"]
    assert gst["No Mail"] is None  # what Zoho has there cannot be a GST number


def test_vendors_become_suppliers(owner, books):
    _companies(books)
    body = {"contactIds": ["3"]}
    assert owner.post(f"{BASE}/companies/vendor", json=body).json()["added"] == 1
    assert owner.post(f"{BASE}/companies/vendor", json=body).json()["skipped"] == ["Steel House"]
    [listed] = owner.get(f"{BASE}/companies/vendor").json()["companies"]
    assert listed["alreadyAdded"] is True


def _invoice(books) -> None:
    row = {
        "invoice_id": "801", "invoice_number": "INV-9", "customer_name": "Kaveri Pumps",
        "reference_number": "PO-77", "date": "2026-12-02", "total": 11800.5, "status": "sent",
    }  # fmt: skip
    books.lists["invoices"] = [row, {**row, "invoice_id": "802", "status": "void", "total": None}]
    books.records["invoices/801"] = row


def test_an_invoice_becomes_a_case_with_its_pdf_once(owner, books):
    _invoice(books)
    buyer = owner.post("/v1/buyers", json={"name": "Kaveri Pumps"}).json()["buyerId"]
    [listed] = owner.get(f"{BASE}/invoices").json()["invoices"]
    assert (listed["total"], listed["buyerId"], listed["alreadyAdded"]) == (
        "11800.50",
        buyer,
        False,
    )

    body = {"buyerId": buyer, "poReference": "PO-77"}
    said = owner.post(f"{BASE}/invoices/801/case", json=body)
    assert said.status_code == 201, said.text
    case = owner.get(f"/v1/cases/{said.json()['caseId']}")
    assert "INV-9.pdf" in case.text + owner.get(f"/v1/cases/{said.json()['caseId']}/documents").text
    assert owner.get(f"{BASE}/invoices").json()["invoices"][0]["alreadyAdded"] is True
    again = owner.post(f"{BASE}/invoices/801/case", json=body)
    assert again.json()["error"]["details"] == {"reason": "duplicate"}


def test_an_unreadable_invoice_leaves_no_empty_case(owner, books):
    _invoice(books)
    case = new_case(owner)
    books.pdf = b"<html>not a pdf</html>"
    body = {"buyerId": case["buyerId"], "poReference": "PO-77"}
    assert owner.post(f"{BASE}/invoices/801/case", json=body).status_code == 409
    assert len(owner.get("/v1/cases").json()["items"]) == 1
