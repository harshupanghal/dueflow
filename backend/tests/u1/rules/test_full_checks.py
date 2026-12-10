"""The full rule set (FR8) over synthetic confirmed values, and the field catalogue."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.rules import fields, money
from app.rules.full_checks import evaluate_all, input_keys


def priced(role: str, qty: str, price: str, total: str, tax: str, grand: str) -> dict[str, str]:
    return {
        f"{role}.poReference": "PO-1",
        f"{role}.line.L1.quantity": qty,
        f"{role}.line.L1.unitPrice": price,
        f"{role}.line.L1.lineTotal": total,
        f"{role}.line.L1.taxRate": "18",
        f"{role}.line.L1.taxAmount": tax,
        f"{role}.taxableTotal": total,
        f"{role}.taxTotal": tax,
        f"{role}.invoiceTotal": grand,
    }


def clean() -> dict[str, str | None]:
    po = priced("po", "100", "125.50", "12550.00", "2259.00", "14809.00")
    inv = priced("invoice", "100", "125.50", "12550.00", "2259.00", "14809.00")
    return {
        **po,
        **inv,
        "po.poValidTill": "2026-06-30",
        "invoice.invoiceDate": "2026-04-12",
        "delivery.line.L1.deliveredQuantity": "100",
        "receipt.line.L1.receivedQuantity": "100",
    }


def outcomes(values: dict[str, str | None]) -> dict[str, str]:
    return {r.rule_id: r.outcome for r in evaluate_all(values)}


def test_clean_case_passes_every_rule() -> None:
    result = outcomes(clean())
    assert set(result) == {
        "PO_INVOICE_REFERENCE",
        "DATE_PO_VALIDITY",
        "PO_INVOICE_QUANTITY",
        "PO_INVOICE_UNIT_PRICE",
        "PO_INVOICE_LINE_TOTAL",
        "PO_INVOICE_TOTAL",
        "INVOICE_LINE_ARITHMETIC",
        "INVOICE_TOTAL_ARITHMETIC",
        "INVOICE_DELIVERY_QUANTITY",
        "INVOICE_RECEIPT_QUANTITY",
    }
    assert set(result.values()) == {"pass"}


@pytest.mark.parametrize(
    ("key", "value", "rule"),
    [
        ("invoice.poReference", "PO-2", "PO_INVOICE_REFERENCE"),
        ("invoice.invoiceDate", "2026-07-01", "DATE_PO_VALIDITY"),
        ("invoice.line.L1.unitPrice", "126", "PO_INVOICE_UNIT_PRICE"),
        ("invoice.line.L1.lineTotal", "12550.01", "PO_INVOICE_LINE_TOTAL"),
        ("invoice.line.L1.lineTotal", "12550.01", "INVOICE_LINE_ARITHMETIC"),
        ("invoice.line.L1.taxAmount", "2259.01", "INVOICE_LINE_ARITHMETIC"),
        ("invoice.invoiceTotal", "14810.00", "INVOICE_TOTAL_ARITHMETIC"),
        ("invoice.invoiceTotal", "14810.00", "PO_INVOICE_TOTAL"),
        ("delivery.line.L1.deliveredQuantity", "110", "INVOICE_DELIVERY_QUANTITY"),
        ("receipt.line.L1.receivedQuantity", "110", "INVOICE_RECEIPT_QUANTITY"),
    ],
)
def test_one_wrong_value_fails_its_rule(key: str, value: str, rule: str) -> None:
    assert outcomes({**clean(), key: value})[rule] == "fail"


@pytest.mark.parametrize(
    ("key", "rule"),
    [
        ("invoice.poReference", "PO_INVOICE_REFERENCE"),
        ("po.poValidTill", "DATE_PO_VALIDITY"),
        ("po.line.L1.unitPrice", "PO_INVOICE_UNIT_PRICE"),
        ("invoice.line.L1.taxRate", "INVOICE_LINE_ARITHMETIC"),
        ("invoice.taxTotal", "INVOICE_TOTAL_ARITHMETIC"),
        ("delivery.line.L1.deliveredQuantity", "INVOICE_DELIVERY_QUANTITY"),
    ],
)
def test_a_missing_input_is_cannot_determine(key: str, rule: str) -> None:
    results = {r.rule_id: r for r in evaluate_all({**clean(), key: None})}
    assert results[rule].outcome == "cannot-determine"
    assert results[rule].missing_items == [key]


def test_missing_delivery_document_is_cannot_determine_but_no_receipt_rule() -> None:
    values = {k: v for k, v in clean().items() if not k.startswith(("delivery.", "receipt."))}
    result = outcomes(values)
    assert result["INVOICE_DELIVERY_QUANTITY"] == "cannot-determine"
    assert "INVOICE_RECEIPT_QUANTITY" not in result


def test_quantity_only_case_runs_only_the_quantity_rule() -> None:
    values: dict[str, str | None] = {
        "po.line.L1.quantity": "100",
        "invoice.line.L1.quantity": "120",
    }
    assert outcomes(values) == {"PO_INVOICE_QUANTITY": "fail"}


def test_arithmetic_rounds_half_up() -> None:
    assert money.line_total(Decimal("3"), Decimal("0.335")) == Decimal("1.01")
    assert money.tax_amount(Decimal("0.25"), Decimal("18")) == Decimal("0.05")


def test_input_keys_name_every_value_a_rule_reads() -> None:
    assert input_keys("PO_INVOICE_UNIT_PRICE", "L1") == [
        "invoice.line.L1.unitPrice",
        "po.line.L1.unitPrice",
    ]
    assert input_keys("DATE_PO_VALIDITY", None) == ["invoice.invoiceDate", "po.poValidTill"]


@pytest.mark.parametrize(
    ("key", "text", "stored"),
    [
        ("po.line.L1.unitPrice", "125.5", "125.50"),
        ("invoice.invoiceTotal", "0", "0.00"),
        ("invoice.line.L1.taxRate", "18.00", "18"),
        ("invoice.currency", " inr ", "INR"),
        ("po.poValidTill", "2026-06-30", "2026-06-30"),
        ("delivery.line.L1.deliveredQuantity", "5.500", "5.5"),
        ("po.poReference", " PO-1 ", "PO-1"),
    ],
)
def test_values_are_stored_canonically(key: str, text: str, stored: str) -> None:
    assert fields.canonical_value(key, text) == stored


@pytest.mark.parametrize(
    ("key", "text"),
    [
        ("po.line.L1.unitPrice", "1.005"),
        ("po.line.L1.unitPrice", "1,000"),
        ("po.line.L1.unitPrice", "-1"),
        ("po.line.L1.taxRate", "101"),
        ("po.currency", "RUPEE"),
        ("po.poValidTill", "30-06-2026"),
        ("po.poValidTill", "2026-02-30"),
        ("po.poReference", "  "),
        ("po.line.L1.quantity", "x"),
        ("po.nonsense", "1"),
    ],
)
def test_bad_values_are_refused(key: str, text: str) -> None:
    with pytest.raises(fields.FieldError):
        fields.canonical_value(key, text)


def test_money_affecting_and_known_keys() -> None:
    assert fields.is_money_affecting("invoice.currency")
    assert fields.is_money_affecting("receipt.line.L1.receivedQuantity")
    assert not fields.is_money_affecting("po.poValidTill")
    assert not fields.is_known("delivery.line.L1.unitPrice")
    assert not fields.is_known("po.nonsense")


def test_a_date_not_in_iso_form_is_refused() -> None:
    with pytest.raises(fields.FieldError):
        fields.canonical_value("po.poDate", "20260630")
    assert not fields.is_money_affecting("po.nonsense")


def test_a_missing_line_amount_makes_the_total_check_cannot_determine() -> None:
    results = {r.rule_id: r for r in evaluate_all({**clean(), "invoice.line.L1.taxAmount": None})}
    total = results["INVOICE_TOTAL_ARITHMETIC"]
    assert total.outcome == "cannot-determine"
    assert total.missing_items == ["invoice.line.L1.taxAmount"]


def test_short_supply_against_a_matching_invoice_is_flagged_for_review_once() -> None:
    short = {
        "delivery.line.L1.deliveredQuantity": "60",
        "receipt.line.L1.receivedQuantity": "60",
    }
    result = outcomes({**clean(), **short})
    assert result["REVIEW_PARTIAL_DELIVERY"] == "review"
    assert "INVOICE_DELIVERY_QUANTITY" not in result and "INVOICE_RECEIPT_QUANTITY" not in result


def test_short_supply_stays_a_failure_when_the_invoice_also_differs_from_the_po() -> None:
    values = {**clean(), "invoice.line.L1.quantity": "120"}
    result = outcomes(values)
    assert result["INVOICE_DELIVERY_QUANTITY"] == "fail"
    assert "REVIEW_PARTIAL_DELIVERY" not in result
