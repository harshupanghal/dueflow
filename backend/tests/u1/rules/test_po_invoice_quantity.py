"""Step 8 (written first): the PO_INVOICE_QUANTITY rule (BR5.2, BR5.3, FR8.1, NFR7.2)."""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from app.rules.po_invoice_quantity import RULE_ID, LineInput, evaluate, evaluate_line


def test_rule_id_is_fixed() -> None:
    assert RULE_ID == "PO_INVOICE_QUANTITY"


def test_pass_when_quantities_are_equal() -> None:
    r = evaluate_line(LineInput("L1", "100", "100"))
    assert (r.outcome, r.line_ref, r.rule_id) == ("pass", "L1", RULE_ID)
    assert r.compared_values == {"poQuantity": "100", "invoiceQuantity": "100", "difference": "0"}
    assert r.missing_items == []


def test_equal_values_with_different_spellings_pass() -> None:
    assert evaluate_line(LineInput("L1", "100.0", "100.000")).outcome == "pass"


def test_fail_reports_signed_difference_invoice_minus_po() -> None:
    r = evaluate_line(LineInput("L1", "100", "120"))
    assert r.outcome == "fail"
    assert r.compared_values == {"poQuantity": "100", "invoiceQuantity": "120", "difference": "20"}
    assert evaluate_line(LineInput("L1", "120", "100")).compared_values["difference"] == "-20"


def test_zero_and_very_large_and_many_digit_quantities_compare_exactly() -> None:
    assert evaluate_line(LineInput("L1", "0", "0")).outcome == "pass"
    assert evaluate_line(LineInput("L1", "999999999999", "999999999999")).outcome == "pass"
    r = evaluate_line(LineInput("L1", "0.001", "0.002"))
    assert r.outcome == "fail" and r.compared_values["difference"] == "0.001"


def test_missing_po_quantity_cannot_be_determined() -> None:
    r = evaluate_line(LineInput("L1", None, "120"))
    assert r.outcome == "cannot-determine"
    assert r.missing_items == ["po.line.L1.quantity"]
    assert r.compared_values == {"invoiceQuantity": "120"}


def test_missing_invoice_quantity_cannot_be_determined() -> None:
    r = evaluate_line(LineInput("L2", "5", None))
    assert (r.outcome, r.missing_items) == ("cannot-determine", ["invoice.line.L2.quantity"])
    assert r.compared_values == {"poQuantity": "5"}


def test_both_missing_lists_both_items() -> None:
    r = evaluate_line(LineInput("L3", None, None))
    assert r.missing_items == ["po.line.L3.quantity", "invoice.line.L3.quantity"]
    assert r.compared_values == {}


def test_unparseable_input_is_treated_as_missing_not_guessed() -> None:
    r = evaluate_line(LineInput("L1", "abc", "120"))
    assert r.outcome == "cannot-determine" and r.missing_items == ["po.line.L1.quantity"]


def test_evaluate_is_deterministic_and_ordered_by_line_reference() -> None:
    lines = [LineInput("L2", "1", "1"), LineInput("L1", "1", "2")]
    first, second = evaluate(lines), evaluate(list(reversed(lines)))
    assert first == second
    assert [r.line_ref for r in first] == ["L1", "L2"]
    assert [r.outcome for r in first] == ["fail", "pass"]


def test_property_style_200_random_decimal_pairs_agree_with_decimal() -> None:
    rng = random.Random(20261207)

    def draw() -> str:
        integer = str(rng.randint(0, 10 ** rng.randint(1, 12) - 1))
        fraction = (
            ""
            if rng.random() < 0.4
            else "." + "".join(rng.choice("0123456789") for _ in range(rng.randint(1, 3)))
        )
        return integer + fraction

    for _ in range(200):
        po, inv = draw(), draw()
        r = evaluate_line(LineInput("L1", po, inv))
        expected_diff = Decimal(inv) - Decimal(po)
        assert (r.outcome == "pass") == (Decimal(po) == Decimal(inv))
        assert Decimal(r.compared_values["difference"]) == expected_diff
        assert r.outcome in {"pass", "fail"}


@pytest.mark.parametrize("bad", ["-1", "1e2", "1000000000000"])
def test_values_outside_the_quantity_format_never_pass(bad: str) -> None:
    assert evaluate_line(LineInput("L1", bad, bad)).outcome == "cannot-determine"
