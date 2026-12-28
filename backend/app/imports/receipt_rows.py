"""Money received, as Zoho Books and Razorpay write it, in DueFlow's terms: fixed code, no I/O.

Only what is certainly a receipt in rupees is read; the rest is counted, not guessed.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.imports.zoho_records import day, number, words
from app.rules.dates import india_today
from app.rules.money import round_money

NEAR = timedelta(days=5)  # a bank books a receipt some days before or after an account does
_MOST = Decimal(10) ** 10


@dataclass(frozen=True)
class Receipt:
    external_id: str
    day: date
    amount: Decimal
    direction: str  # credit | debit
    party: str
    reference: str


def _usable(amount: Decimal | None) -> Decimal | None:
    """More than two decimals would have to be rounded, so such an amount is not taken."""
    if amount is None or not 0 < amount < _MOST or round_money(amount) != amount:
        return None
    return round_money(amount)


def zoho_receipt(row: dict[str, Any]) -> Receipt | None:
    """A customer payment. Its invoice numbers come first, so it finds its case by them."""
    record, on, amount = (
        words(row, "payment_id"),
        day(row, "date"),
        _usable(number(row.get("amount"))),
    )
    if not record or on is None or amount is None or words(row, "currency_code") not in ("", "INR"):
        return None
    texts = (
        words(row, "invoice_numbers"),
        words(row, "reference_number"),
        words(row, "payment_mode"),
    )
    reference = ", ".join(t for t in texts if t)
    return Receipt(
        f"zoho:{record}"[:80], on, amount, "credit", words(row, "customer_name"), reference
    )


def razorpay_receipt(row: dict[str, Any]) -> Receipt | None:
    """A payment at the amount the buyer paid, before Razorpay's fee, or a refund going out."""
    record, kind, paise = words(row, "entity_id"), words(row, "type"), number(row.get("amount"))
    made, amount = (
        number(row.get("created_at")),
        _usable(paise / 100 if paise is not None else None),
    )
    if (
        not record
        or kind not in ("payment", "refund")
        or amount is None
        or made is None
        or not 0 < made < 10**11
        or words(row, "currency") not in ("", "INR")
    ):
        return None
    on = india_today(datetime.fromtimestamp(int(made), UTC))
    texts = (words(row, "order_receipt"), words(row, "description"), words(row, "method"), record)
    reference = ", ".join(t for t in texts if t)
    direction = "credit" if kind == "payment" else "debit"
    return Receipt(f"razorpay:{record}"[:80], on, amount, direction, "", reference)


def state_of(
    receipt: Receipt, added: Iterable[str], credits: Sequence[tuple[date, Decimal]]
) -> str:
    """``maybe``: a credit of the same amount is here from about that day, so a person decides."""
    if receipt.external_id in added:
        return "added"
    if receipt.direction == "credit" and any(
        amount == receipt.amount and abs(on - receipt.day) <= NEAR for on, amount in credits
    ):
        return "maybe"
    return "new"
