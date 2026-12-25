"""Missing documents and references that do not agree, within a case and across cases."""

from __future__ import annotations

from datetime import date

from app.compliance.case_checks import (
    DOCUMENT_TYPES,
    CaseRecord,
    Finding,
    check_cases,
    financial_year,
    unread,
)

ALL = {"po": "h1", "invoice": "h2", "delivery-evidence": "h3", "buyer-receipt": "h4"}
GOOD = {
    "po.poReference": "PO-1",
    "po.poDate": "2026-01-01",
    "invoice.poReference": "po - 1",
    "invoice.invoiceNumber": "INV-1",
    "invoice.invoiceDate": "2026-01-10",
    "delivery.deliveryDate": "2026-01-10",
    "receipt.receiptDate": "2026-01-10",
}


def case(case_id: str = "a", **changes) -> CaseRecord:
    fields = {"po_reference": "PO-1", "invoice_number": "INV-1", "documents": ALL, "values": GOOD}
    return CaseRecord(case_id, **{**fields, **changes})


def one(record: CaseRecord, required=DOCUMENT_TYPES) -> list[Finding]:
    return check_cases([record], required)[record.case_id]


def test_a_complete_case_with_agreeing_references_has_no_finding() -> None:
    assert one(case()) == []
    assert unread(case()) == []


def test_only_documents_the_workspace_asks_for_are_missing() -> None:
    held = case(documents={"po": "h1"})
    assert one(held) == [
        Finding("missing-document", "invoice"),
        Finding("missing-document", "delivery-evidence"),
        Finding("missing-document", "buyer-receipt"),
    ]
    assert one(held, {"po", "invoice"}) == [Finding("missing-document", "invoice")]
    assert one(held, set()) == []


def test_a_reference_that_differs_names_both_sides() -> None:
    wrong = {**GOOD, "po.poReference": "PO-9", "invoice.invoiceNumber": "INV-01"}
    assert one(case(values=wrong)) == [
        Finding("reference-differs", "po.poReference", "PO-1", "PO-9"),
        Finding("reference-differs", "invoice.invoiceNumber", "INV-1", "INV-01"),
    ]
    assert one(case(values=wrong, invoice_number=None, po_reference="po-9")) == [
        Finding("reference-differs", "invoice.poReference", "po-9", "po - 1")
    ]


def test_dates_in_the_wrong_order_are_stated_and_an_unreadable_date_is_not_judged() -> None:
    early = {**GOOD, "invoice.invoiceDate": "2025-12-30", "receipt.receiptDate": "2026-01-09"}
    assert one(case(values=early)) == [
        Finding("date-order", "po.poDate invoice.invoiceDate", "2026-01-01", "2025-12-30"),
        Finding(
            "date-order", "delivery.deliveryDate receipt.receiptDate", "2026-01-10", "2026-01-09"
        ),
    ]
    assert one(case(values={**GOOD, "po.poDate": "January", "receipt.receiptDate": None})) == []


def test_unread_lists_only_fields_of_documents_that_are_there() -> None:
    assert unread(case(documents={"po": "h1"}, values={})) == ["po.poReference", "po.poDate"]
    assert unread(case(values={**GOOD, "delivery.deliveryDate": None})) == ["delivery.deliveryDate"]


def test_one_invoice_number_on_two_cases_unless_the_series_started_again() -> None:
    first = case("a", documents={})
    second = case("b", documents={}, invoice_number="inv-1", values={})
    found = check_cases([first, second], set())
    assert found["a"] == [
        Finding("invoice-number-reused", "invoice.invoiceNumber", "INV-1", "inv-1", "b")
    ]
    assert found["b"][0].other_case_id == "a"
    later = case("b", documents={}, values={**GOOD, "invoice.invoiceDate": "2026-04-01"})
    assert check_cases([first, later], set()) == {"a": [], "b": []}
    none = case("b", documents={}, invoice_number=None, values={})
    assert check_cases([first, none], set())["a"] == []


def test_the_same_file_on_two_cases_except_a_purchase_order_invoiced_in_parts() -> None:
    first = case("a", documents={"po": "h1", "invoice": "h2"})
    second = case(
        "b", documents={"po": "h1", "invoice": "h2"}, invoice_number="INV-2",
        values={**GOOD, "invoice.invoiceNumber": "INV-2"},
    )  # fmt: skip
    assert check_cases([first, second], set()) == {
        "a": [Finding("same-file", "invoice", other_case_id="b")],
        "b": [Finding("same-file", "invoice", other_case_id="a")],
    }


def test_the_financial_year_starts_in_april() -> None:
    assert financial_year(date(2026, 3, 31)) == 2025
    assert financial_year(date(2026, 4, 1)) == 2026
