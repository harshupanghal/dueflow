"""Splitting one bank receipt across invoices (pure money rule, 100% coverage floor)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.payments.allocation_rules import unallocated


def D(text: str) -> Decimal:  # noqa: N802 - reads like a literal
    return Decimal(text)


def test_what_is_left_after_the_split_is_exact() -> None:
    assert unallocated(D("82600.00"), [D("59000.00"), D("23600.00")]) == D("0.00")
    assert unallocated(D("100.00"), [D("33.33"), D("33.33")]) == D("33.34")


def test_more_than_the_receipt_is_refused_by_one_paisa() -> None:
    assert unallocated(D("100.00"), [D("60.00"), D("40.01")]) is None


@pytest.mark.parametrize("bad", [[], [D("0")], [D("10"), D("-1")]])
def test_a_split_needs_positive_parts(bad: list[Decimal]) -> None:
    with pytest.raises(ValueError):
        unallocated(D("100.00"), bad)
