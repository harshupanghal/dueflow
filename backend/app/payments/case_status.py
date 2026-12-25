"""Payment status of one case: how much of its confirmed invoice total is still due.

Pure money rule (fixed code, no AI, no I/O): exact decimals, half-up to 2 places, no tolerance
(``docs/quality/rounding-rule.md``). ``received`` adds up every bank credit linked to the case;
``adjusted`` adds up the credit notes, TDS and deductions a person recorded. ``outstanding`` is the
total minus both, negative when overpaid. ``paid`` means the bank received it all; an invoice cleared
partly or wholly by adjustments is ``settled``. With no confirmed invoice total the status is
``total-unknown`` and nothing is guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.rules.money import round_money


@dataclass(frozen=True)
class PaymentStatus:
    status: str  # unpaid | part-paid | paid | settled | overpaid | total-unknown
    received: Decimal
    adjusted: Decimal
    outstanding: Decimal | None


def payment_status(
    invoice_total: Decimal | None,
    credits: Sequence[Decimal],
    adjustments: Sequence[Decimal] = (),
) -> PaymentStatus:
    if any(amount <= 0 for amount in credits):
        raise ValueError("a received amount must be positive")
    if any(amount <= 0 for amount in adjustments):
        raise ValueError("an adjustment must be positive")
    received = round_money(sum(credits, Decimal("0")))
    adjusted = round_money(sum(adjustments, Decimal("0")))
    if invoice_total is None:
        return PaymentStatus("total-unknown", received, adjusted, None)
    outstanding = round_money(invoice_total) - received - adjusted
    if received == 0 and outstanding > 0:
        status = "unpaid"
    elif outstanding > 0:
        status = "part-paid"
    elif outstanding == 0:
        status = "settled" if adjusted > 0 else "paid"
    else:
        status = "overpaid"
    return PaymentStatus(status, received, adjusted, outstanding)
