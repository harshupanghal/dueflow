"""BR2.3, NFR7.1: exact decimal arithmetic for the packs (written before the module)."""

from decimal import Decimal

import pytest

from fixture_checks import money

LINE = {
    "quantity": "100",
    "unitPrice": "125.50",
    "lineTotal": "12550.00",
    "taxRate": "18",
    "taxAmount": "2259.00",
}
TOTALS = {"taxableTotal": "12550.00", "taxTotal": "2259.00", "invoiceTotal": "14809.00"}


def test_parse_amount_is_exact_decimal():
    assert money.parse_amount("125.50") == Decimal("125.50")
    assert money.parse_amount("0") == Decimal("0")
    assert isinstance(money.parse_amount("7"), Decimal)


@pytest.mark.parametrize(
    "bad", ["", "abc", "-1", "1e5", "NaN", "1,000.00", " 5", "5 ", "1.", ".5", "१२"]
)
def test_parse_amount_rejects_anything_but_plain_digits(bad):
    with pytest.raises(money.MoneyError):
        money.parse_amount(bad)


def test_money_error_never_echoes_the_input():
    with pytest.raises(money.MoneyError) as caught:
        money.parse_amount("CANARY-secret-text")
    assert "CANARY" not in str(caught.value)


def test_rounding_is_half_up_to_two_decimals():
    assert money.round_money(Decimal("20.979")) == Decimal("20.98")
    assert money.round_money(Decimal("2.345")) == Decimal("2.35")  # half up, not half even
    assert money.round_money(Decimal("2.344")) == Decimal("2.34")
    assert str(money.round_money(Decimal("5"))) == "5.00"


def test_line_total_and_tax_amount_pk01_rounding_case():
    total = money.line_total(Decimal("333"), Decimal("0.35"))
    assert total == Decimal("116.55")
    assert money.tax_amount(total, Decimal("18")) == Decimal("20.98")  # 20.979 rounded half up


def test_zero_quantity_and_zero_price_give_zero():
    assert money.line_total(Decimal("0"), Decimal("9.99")) == Decimal("0.00")
    assert money.tax_amount(Decimal("0.00"), Decimal("18")) == Decimal("0.00")


def test_totals_sum_lines_and_add_tax():
    taxable, tax, total = money.totals(
        [Decimal("12550.00"), Decimal("2375.00"), Decimal("116.55")],
        [Decimal("2259.00"), Decimal("427.50"), Decimal("20.98")],
    )
    assert (taxable, tax, total) == (Decimal("15041.55"), Decimal("2707.48"), Decimal("17749.03"))


def test_many_lines_do_not_drift():
    lines = [Decimal("0.10")] * 1000
    taxable, tax, total = money.totals(lines, [Decimal("0.02")] * 1000)
    assert (taxable, tax, total) == (Decimal("100.00"), Decimal("20.00"), Decimal("120.00"))


def test_consistent_document_has_no_findings():
    assert money.check_priced_document([LINE], TOTALS) == []


def test_wrong_line_total_tax_and_totals_are_found_by_index():
    bad_line = {**LINE, "lineTotal": "12551.00"}
    findings = money.check_priced_document([bad_line], TOTALS)
    assert any("line 1" in f and "line total" in f for f in findings)
    bad_tax = {**LINE, "taxAmount": "2259.01"}
    assert any(
        "line 1" in f and "tax amount" in f for f in money.check_priced_document([bad_tax], TOTALS)
    )
    bad_totals = {**TOTALS, "taxableTotal": "1.00", "taxTotal": "1.00", "invoiceTotal": "1.00"}
    findings = money.check_priced_document([LINE], bad_totals)
    assert {"taxable total", "tax total", "invoice total"} <= {
        f.split(" printed")[0] for f in findings
    }


def test_malformed_or_missing_values_are_findings_not_crashes():
    findings = money.check_priced_document(
        [{**LINE, "quantity": "ten"}, {"unitPrice": "1.00"}], {"taxableTotal": "x"}
    )
    assert any("line 1" in f and "not a plain decimal" in f for f in findings)
    assert any("line 2" in f and "missing" in f for f in findings)
    assert any("totals" in f and "missing" in f for f in findings)
    assert not any("ten" in f for f in findings)


def test_document_without_lines_is_a_finding():
    assert money.check_priced_document([], TOTALS) == ["document has no lines"]
