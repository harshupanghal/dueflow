"""Step 7 (written first): quantity canonical form, comparison and difference (BR4.2, BR5.2, NFR7.1)."""

from __future__ import annotations

import hashlib
from decimal import Decimal

import pytest

from app.rules.quantity import Quantity, QuantityError, canonical, difference, parse_quantity


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("100", "100"),
        ("0", "0"),
        ("0.5", "0.5"),
        ("100.50", "100.5"),  # trailing fraction zero removed
        ("100.000", "100"),  # all-zero fraction removed
        ("0.000", "0"),
        ("999999999999", "999999999999"),  # 12 integer digits
        ("1.001", "1.001"),  # 3 fraction digits
        ("12.340", "12.34"),
    ],
)
def test_valid_quantities_have_a_canonical_form(text: str, expected: str) -> None:
    assert canonical(parse_quantity(text)) == expected
    assert isinstance(parse_quantity(text), Quantity)


@pytest.mark.parametrize(
    "text",
    [
        "",  # empty
        "1000000000000",  # 13 integer digits
        "1.0001",  # 4 fraction digits
        "-1",  # negative
        "+1",  # explicit sign
        "007",  # leading zeros
        "00",  # leading zeros on zero
        "00.5",
        "1e3",  # exponent
        "1E3",
        "NaN",
        "Infinity",
        "-0",
        ".5",  # no integer part
        "5.",  # trailing point
        "1,000",  # thousands separator
        " 5",  # whitespace is not trimmed here
        "5 ",
        "1_000",
        "१२३",  # non-ASCII digits
        "0x10",
    ],
)
def test_invalid_quantities_are_refused(text: str) -> None:
    with pytest.raises(QuantityError):
        parse_quantity(text)


def test_non_string_input_is_refused() -> None:
    with pytest.raises(QuantityError):
        parse_quantity(100)  # type: ignore[arg-type]


def test_equal_values_with_different_spellings_compare_and_hash_equally() -> None:
    a, b, c = parse_quantity("100"), parse_quantity("100.0"), parse_quantity("100.000")
    assert a == b == c
    assert len({a, b, c}) == 1
    digests = {hashlib.sha256(canonical(q).encode()).hexdigest() for q in (a, b, c)}
    assert len(digests) == 1
    assert parse_quantity("1") != parse_quantity("2")


def test_value_is_an_exact_decimal_not_a_float() -> None:
    q = parse_quantity("0.1")
    assert q.value == Decimal("0.1")
    assert isinstance(q.value, Decimal)
    # 0.1 + 0.2 is exactly 0.3 with decimals (it is not with binary floats).
    assert parse_quantity("0.1").value + parse_quantity("0.2").value == parse_quantity("0.3").value


@pytest.mark.parametrize(
    ("po", "invoice", "expected"),
    [
        ("100", "120", "20"),
        ("120", "100", "-20"),
        ("100", "100", "0"),
        ("0", "0", "0"),
        ("0.5", "0.25", "-0.25"),
        ("1.001", "1", "-0.001"),
        ("999999999999", "0", "-999999999999"),
        ("0.100", "0.300", "0.2"),
        ("10", "10.500", "0.5"),
    ],
)
def test_difference_is_invoice_minus_po_as_a_signed_canonical_string(
    po: str, invoice: str, expected: str
) -> None:
    assert difference(parse_quantity(po), parse_quantity(invoice)) == expected


def test_difference_never_prints_negative_zero_or_an_exponent() -> None:
    out = difference(parse_quantity("5"), parse_quantity("5"))
    assert out == "0" and "-" not in out
    big = difference(parse_quantity("999999999999"), parse_quantity("0.001"))
    assert "E" not in big and "e" not in big
    assert big == "-999999999998.999"
