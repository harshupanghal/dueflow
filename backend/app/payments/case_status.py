"""Payment status of one case: how much of its confirmed invoice total the bank says arrived.

Pure money rule (fixed code, no AI, no I/O): exact decimals, half-up to 2 places, no tolerance
(``docs/quality/rounding-rule.md``). ``received`` adds up every bank credit linked to the case;
``outstanding`` is the total minus that, negative when overpaid. With no confirmed invoice total
the status is ``total-unknown`` and nothing is guessed.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.rules.money import round_money


@dataclass(frozen=True)
class PaymentStatus:
    status: str  # unpaid | part-paid | paid | overpaid | total-unknown
    received: Decimal
    outstanding: Decimal | None


def payment_status(invoice_total: Decimal | None, credits: Sequence[Decimal]) -> PaymentStatus:
    if any(amount <= 0 for amount in credits):
        raise ValueError("a received amount must be positive")
    received = round_money(sum(credits, Decimal("0")))
    if invoice_total is None:
        return PaymentStatus("total-unknown", received, None)
    outstanding = round_money(invoice_total) - received
    if received == 0 and outstanding > 0:
        status = "unpaid"
    elif outstanding > 0:
        status = "part-paid"
    elif outstanding == 0:
        status = "paid"
    else:
        status = "overpaid"
    return PaymentStatus(status, received, outstanding)
