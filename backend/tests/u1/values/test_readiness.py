"""Readiness and field-key rules (BR4.1, BR4.5, BR5.1), written before the code (validation rules)."""

from __future__ import annotations

import pytest

from app.platform.errors import AppError
from app.values.readiness import (
    ValueState,
    assess,
    is_money_affecting,
    line_ref_of,
    validate_value_text,
)


def V(key: str, status: str = "confirmed", *, money: bool = True) -> ValueState:
    return ValueState(key, money, status)


def test_ready_when_all_quantities_confirmed_and_lines_match() -> None:
    r = assess(
        [
            V("po.line.L1.quantity"),
            V("invoice.line.L1.quantity", "corrected"),
            V("po.poReference", "unconfirmed", money=False),
        ]
    )
    assert r.ready and r.unconfirmed == [] and r.unmatched == []


def test_unconfirmed_and_unresolved_quantities_block_and_are_listed() -> None:
    r = assess(
        [V("po.line.L1.quantity", "unconfirmed"), V("invoice.line.L1.quantity", "unresolved")]
    )
    assert not r.ready
    assert r.unconfirmed == ["invoice.line.L1.quantity", "po.line.L1.quantity"]


def test_non_money_values_never_block() -> None:
    r = assess(
        [
            V("po.line.L1.quantity"),
            V("invoice.line.L1.quantity"),
            V("invoice.poReference", "unresolved", money=False),
        ]
    )
    assert r.ready


def test_unmatched_lines_are_listed_from_both_sides() -> None:
    r = assess(
        [
            V("po.line.L1.quantity"),
            V("po.line.L2.quantity"),
            V("invoice.line.L1.quantity"),
            V("invoice.line.L9.quantity"),
        ]
    )
    assert not r.ready and r.unmatched == ["L2", "L9"]


def test_unreadable_line_placeholder_is_an_unmatched_line() -> None:
    r = assess(
        [
            V("po.line.L1.quantity"),
            V("invoice.line.L1.quantity"),
            V("po.line.unreadable-1.quantity", "unresolved"),
        ]
    )
    assert not r.ready and r.unmatched == ["unreadable-1"]
    assert "po.line.unreadable-1.quantity" in r.unconfirmed


def test_no_lines_at_all_is_not_ready() -> None:
    assert not assess([]).ready
    assert not assess([V("po.poReference", "confirmed", money=False)]).ready


def test_line_ref_and_money_flag_come_from_the_field_catalogue() -> None:
    assert line_ref_of("po.line.L1.quantity") == ("po", "L1")
    assert line_ref_of("invoice.line.A.B.quantity") == (
        "invoice",
        "A.B",
    )  # opaque reference may hold dots
    assert line_ref_of("po.poReference") is None
    assert is_money_affecting("po.line.L1.quantity") and not is_money_affecting(
        "invoice.poReference"
    )


@pytest.mark.parametrize("key", ["po.poReference", "invoice.poReference"])
def test_reference_value_is_trimmed_text_up_to_60_characters(key: str) -> None:
    assert validate_value_text(key, "  PO-100 ") == "PO-100"
    for bad in ("", "   ", "x" * 61):
        with pytest.raises(AppError) as err:
            validate_value_text(key, bad)
        assert err.value.code == "validation_failed"


def test_quantity_value_is_canonicalised_and_validated() -> None:
    assert validate_value_text("po.line.L1.quantity", "100.50") == "100.5"
    for bad in ("-1", "1e3", "abc", "1.2345", ""):
        with pytest.raises(AppError):
            validate_value_text("po.line.L1.quantity", bad)
    with pytest.raises(AppError):
        validate_value_text("po.unknownField", "1")
