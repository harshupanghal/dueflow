"""Payment status of one case (pure money rule, 100% coverage floor): written before the code.

Exact decimals, half-up to 2 places, no tolerance (docs/quality/rounding-rule.md). An unknown
invoice total is reported as unknown, never guessed (vision principle "known versus unknown").
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.payments.case_status import payment_status


def D(text: str) -> Decimal:  # noqa: N802 - reads like a literal
    return Decimal(text)


def test_nothing_received_is_unpaid() -> None:
    s = payment_status(D("1180.00"), [])
    assert (s.status, s.received, s.outstanding) == ("unpaid", D("0.00"), D("1180.00"))


def test_exact_payment_is_paid() -> None:
    s = payment_status(D("1180.00"), [D("1180.00")])
    assert (s.status, s.received, s.outstanding) == ("paid", D("1180.00"), D("0.00"))


def test_several_credits_add_up() -> None:
    s = payment_status(D("1180.00"), [D("500.00"), D("680.00")])
    assert (s.status, s.received, s.outstanding) == ("paid", D("1180.00"), D("0.00"))


def test_short_payment_is_part_paid_with_the_outstanding_amount() -> None:
    s = payment_status(D("1180.00"), [D("1000.00")])
    assert (s.status, s.outstanding) == ("part-paid", D("180.00"))


def test_overpayment_shows_a_negative_outstanding() -> None:
    s = payment_status(D("1180.00"), [D("1200.00")])
    assert (s.status, s.outstanding) == ("overpaid", D("-20.00"))


def test_no_tolerance_one_paisa_short_is_part_paid() -> None:
    assert payment_status(D("1180.00"), [D("1179.99")]).status == "part-paid"


def test_amounts_are_rounded_half_up_before_comparing() -> None:
    s = payment_status(D("1180.005"), [D("1180.01")])
    assert (s.status, s.outstanding) == ("paid", D("0.00"))


def test_unknown_total_is_reported_not_guessed() -> None:
    s = payment_status(None, [D("500.00")])
    assert (s.status, s.received, s.outstanding) == ("total-unknown", D("500.00"), None)


def test_unknown_total_with_nothing_received() -> None:
    s = payment_status(None, [])
    assert (s.status, s.received, s.outstanding) == ("total-unknown", D("0.00"), None)


@pytest.mark.parametrize("bad", [D("0"), D("-1.00")])
def test_received_amounts_must_be_positive(bad: Decimal) -> None:
    with pytest.raises(ValueError):
        payment_status(D("100.00"), [bad])
