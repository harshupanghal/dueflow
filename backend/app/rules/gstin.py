"""GST numbers (GSTIN): the form of one and its check character. Fixed code, no I/O.

A number that passes is well formed. Whether it was ever given to a business is for the GST
register to say.
"""

from __future__ import annotations

import re

_FORM = re.compile(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z][A-Z][0-9A-Z]")
_SIGNS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _check_character(first: str) -> str:
    total = 0
    for at, sign in enumerate(first):
        product = _SIGNS.index(sign) * (1 + at % 2)
        total += product // 36 + product % 36
    return _SIGNS[-total % 36]


def read_gstin(text: str) -> str | None:
    """The number in capitals without spaces, or ``None`` when it cannot be a GST number."""
    number = "".join(text.split()).upper()
    if not _FORM.fullmatch(number) or _check_character(number[:14]) != number[14]:
        return None
    return number
