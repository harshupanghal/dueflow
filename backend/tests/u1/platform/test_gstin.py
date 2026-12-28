"""The form and the check character of a GST number."""

from __future__ import annotations

import pytest

from app.rules.gstin import read_gstin
from tests.u1.gst.numbers import BUYER, SELLER

GOOD = [BUYER, SELLER, "29" + "SYNTH0003C" + "1Z9"]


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


@pytest.mark.parametrize("text", ["", BUYER[:14], f"{BUYER}J", f"AB{BUYER[2:]}", f"२{BUYER[1:]}"])
def test_what_has_not_the_form_is_refused(text) -> None:
    assert read_gstin(text) is None
