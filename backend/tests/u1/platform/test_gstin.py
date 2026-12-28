"""The form and the check character of a GST number."""

from __future__ import annotations

import pytest

from app.rules.gstin import read_gstin

GOOD = ["27AAPFU0939F1ZV", "29AAICP2912R1ZR", "29AAGCB7383J1Z4"]


@pytest.mark.parametrize("number", GOOD)
def test_a_real_form_is_taken_however_it_is_typed(number) -> None:
    assert read_gstin(number) == number
    assert read_gstin(f" {number[:2]} {number[2:].lower()} ") == number


@pytest.mark.parametrize("number", GOOD)
def test_one_wrong_character_is_noticed(number) -> None:
    for at in range(15):
        for sign in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if sign != number[at]:
                assert read_gstin(number[:at] + sign + number[at + 1 :]) is None


@pytest.mark.parametrize(
    "text", ["", "27AAPFU0939F1Z", "27AAPFU0939F1ZVV", "ABAPFU0939F1ZVA", "२7AAPFU0939F1ZV"]
)
def test_what_has_not_the_form_is_refused(text) -> None:
    assert read_gstin(text) is None
