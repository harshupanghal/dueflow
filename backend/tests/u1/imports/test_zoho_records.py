"""What a Zoho record says in our terms, without a server."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.documents.csv_table import LineFileError
from app.imports import zoho_records as records
from app.inventory.line_files import read_stock


def _order(**more):
    line = {"name": "Rod 12 mm", "sku": "ROD-12", "quantity": Decimal("40.0"), "unit": "KG"}
    return {
        "customer_name": " Kaveri  Pumps ",
        "salesorder_number": "SO-1",
        "date": "2026-12-01",
        "line_items": [line],
        **more,
    }


def test_an_order_keeps_the_buyers_own_number_when_there_is_one():
    found = records.order(_order(reference_number="PO-77", shipment_date="2026-12-20"))
    assert (found.party, found.reference) == ("Kaveri Pumps", "PO-77")
    assert found.ordered_on.isoformat() == "2026-12-01"
    assert found.due_on.isoformat() == "2026-12-20"
    [line] = found.lines
    assert (line.item, line.quantity, line.unit) == ("ROD-12", "40", "kg")
    assert found.problems == []
    assert records.order(_order(shipment_date="")).reference == "SO-1"
    assert records.order(_order(shipment_date="")).due_on is None


def test_the_same_item_twice_is_added_up():
    line = {"name": "Rod", "quantity": 2, "unit": "nos"}
    [found] = records.order(_order(line_items=[line, line])).lines
    assert (found.item, found.quantity) == ("Rod", "4")


@pytest.mark.parametrize("quantity", [0, None, True, "many", Decimal("1.2345"), Decimal("NaN"), -1])
def test_a_quantity_that_cannot_be_read_is_named(quantity):
    found = records.order(_order(line_items=[{"name": "Rod", "quantity": quantity}]))
    assert found.lines == []
    assert found.problems == ["Rod: the quantity could not be read."]


def test_an_order_without_what_it_needs_says_so():
    assert "missing" in records.order(_order(date="soon")).problems[0]
    assert records.order(_order(line_items=[])).problems == ["It has no items."]
    nameless = records.order(_order(line_items=[{"quantity": 1}]))
    assert nameless.problems == ["A line: the quantity could not be read."]


def test_stock_is_a_count_that_the_import_reads():
    data, left_out = records.stock_file(
        [
            {"name": "Rod", "sku": "ROD-12", "unit": "kg", "stock_on_hand": Decimal("12.50")},
            {"name": "Bolt, M8", "unit": "nos", "stock_on_hand": "0"},
            {"name": "Cutting work", "unit": "hrs", "stock_on_hand": ""},
            {"name": "Delivery"},
        ]
    )
    assert left_out == 2
    lines = read_stock(data)
    assert [(x.code, x.quantity) for x in lines] == [("ROD-12", Decimal("12.5")), ("Bolt, M8", 0)]


@pytest.mark.parametrize(
    ("rows", "words"),
    [
        ([], "no stock on hand"),
        ([{"name": "Rod", "stock_on_hand": -2}], "Rod: Zoho Books shows less than zero"),
        ([{"name": "x" * 61, "stock_on_hand": 2}], "cannot be used"),
        ([{"name": "Rod", "stock_on_hand": "1.23456"}], "cannot be used"),
        (
            [{"name": "A", "sku": "R1", "stock_on_hand": 2}, {"name": "r1", "stock_on_hand": 1}],
            "have the code r1",
        ),
    ],
)
def test_stock_that_cannot_be_trusted_is_refused_by_name(rows, words):
    with pytest.raises(LineFileError, match=words):
        records.stock_file(rows)


def test_a_company_comes_with_its_main_contact():
    people = [
        {"first_name": "B", "email": "b@x.example.test"},
        {"first_name": "Asha", "last_name": "Rao", "email": "a@x.example.test",
         "is_primary_contact": True},
        "nonsense",
    ]  # fmt: skip
    found = records.company(
        {"contact_name": "K", "company_name": "Kaveri", "contact_persons": people}
    )
    assert found == records.Company("Kaveri", "Asha Rao", "a@x.example.test", "")
    alone = records.company({"contact_name": "Kaveri", "email": "k@x.example.test"})
    assert alone == records.Company("Kaveri", "Kaveri", "k@x.example.test", "")
