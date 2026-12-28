"""Money received as Zoho Books and Razorpay write it, read exactly or not at all."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.imports.receipt_rows import Receipt, razorpay_receipt, state_of, zoho_receipt

ZOHO = {
    "payment_id": "9001", "date": "2026-12-05", "amount": Decimal("11800.50"),
    "invoice_numbers": "INV-9, INV-10", "reference_number": "NEFT77", "payment_mode": "banktransfer",
    "customer_name": "Kaveri Pumps",
}  # fmt: skip
RAZORPAY = {
    "entity_id": "pay_1", "type": "payment", "amount": 1180050, "credit": 1150000, "fee": 30050,
    "currency": "INR", "created_at": 1796495400, "order_receipt": "INV-9", "method": "upi",
    "description": None,
}  # fmt: skip


def test_a_zoho_payment_names_its_invoices_first() -> None:
    assert zoho_receipt(ZOHO) == Receipt(
        "zoho:9001", date(2026, 12, 5), Decimal("11800.50"), "credit", "Kaveri Pumps",
        "INV-9, INV-10, NEFT77, banktransfer",
    )  # fmt: skip


def test_a_razorpay_payment_counts_what_the_buyer_paid_on_the_day_in_india() -> None:
    found = razorpay_receipt(RAZORPAY)  # 18:30 UTC on 5 December is midnight on the 6th in India
    assert found == Receipt(
        "razorpay:pay_1", date(2026, 12, 6), Decimal("11800.50"), "credit", "", "INV-9, upi, pay_1"
    )
    refund = razorpay_receipt({**RAZORPAY, "entity_id": "rfnd_1", "type": "refund"})
    assert refund is not None and refund.direction == "debit"


@pytest.mark.parametrize(
    "over",
    [
        {"payment_id": ""}, {"date": "soon"}, {"amount": 0}, {"amount": -5}, {"amount": None},
        {"amount": Decimal("1.234")}, {"amount": 10**10}, {"currency_code": "USD"},
    ],
)  # fmt: skip
def test_a_zoho_row_that_is_no_exact_receipt_in_rupees_is_left_out(over) -> None:
    assert zoho_receipt({**ZOHO, **over}) is None


@pytest.mark.parametrize(
    "over",
    [
        {"entity_id": None}, {"type": "adjustment"}, {"type": "transfer"}, {"amount": "x"},
        {"amount": Decimal("0.5")}, {"created_at": None}, {"created_at": 0},
        {"created_at": 10**12}, {"currency": "USD"},
    ],
)  # fmt: skip
def test_a_razorpay_row_that_is_no_exact_receipt_in_rupees_is_left_out(over) -> None:
    assert razorpay_receipt({**RAZORPAY, **over}) is None


def test_a_receipt_that_may_be_in_a_bank_statement_is_marked() -> None:
    receipt = zoho_receipt(ZOHO)
    refund = razorpay_receipt({**RAZORPAY, "type": "refund"})
    assert receipt is not None and refund is not None
    near = [(date(2026, 12, 10), Decimal("11800.50"))]
    assert state_of(receipt, {"zoho:9001"}, near) == "added"
    assert state_of(receipt, set(), near) == "maybe"
    assert state_of(refund, set(), near) == "new"
    assert state_of(receipt, set(), [(date(2026, 12, 11), Decimal("11800.50"))]) == "new"
    assert state_of(receipt, set(), [(date(2026, 12, 5), Decimal("11800.49"))]) == "new"
