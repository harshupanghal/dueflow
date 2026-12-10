"""Field-key catalogue, value validation and readiness (BR4.1, BR4.2, BR4.5, BR5.1): pure, no I/O.

The catalogue itself is ``rules/fields.py``. The money-affecting flag comes from it, never from a
caller. Line matching is judged on PO and invoice quantity keys.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.platform.errors import validation_failed
from app.rules import fields, matching

_LINE_QUANTITY = re.compile(r"(po|invoice)\.line\.(.+)\.quantity")
CONFIRMED_STATUSES = frozenset({"confirmed", "corrected"})


@dataclass(frozen=True)
class ValueState:
    field_key: str
    money_affecting: bool
    status: str


@dataclass(frozen=True)
class Readiness:
    unconfirmed: list[str]
    unmatched: list[str]
    has_lines: bool

    @property
    def ready(self) -> bool:
        return self.has_lines and not self.unconfirmed and not self.unmatched


def line_ref_of(field_key: str) -> tuple[str, str] | None:
    """``(role, lineRef)`` for a line quantity key, else ``None``."""
    match = _LINE_QUANTITY.fullmatch(field_key)
    return (match.group(1), match.group(2)) if match else None


def is_known(field_key: str) -> bool:
    return fields.is_known(field_key)


def is_money_affecting(field_key: str) -> bool:
    return fields.is_money_affecting(field_key)


def validate_value_text(field_key: str, text: str) -> str:
    """The stored form of a typed value, or a 422 naming the field at fault."""
    if not fields.is_known(field_key):
        raise validation_failed("fieldKey", "That field is not known.")
    try:
        return fields.canonical_value(field_key, text)
    except fields.FieldError as exc:
        raise validation_failed("value", str(exc)) from None


def assess(values: list[ValueState], matches: Sequence[matching.Match] = ()) -> Readiness:
    """Which money-affecting values are unconfirmed and which PO or invoice lines have no partner.

    A PO line may be marked as having no match. Once a person has decided about every PO line that
    needed it, invoice lines left over no longer block: their checks say they cannot be determined.
    """
    mapped = matching.apply(
        {v.field_key: None if v.status == "unresolved" else "" for v in values}, matches
    )
    unconfirmed = sorted(
        v.field_key
        for v in values
        if v.money_affecting
        and v.status not in CONFIRMED_STATUSES
        and v.field_key not in mapped.dropped
    )
    po_lines: set[str] = set()
    invoice_lines: set[str] = set()
    for key in mapped.values:
        parsed = line_ref_of(key)
        if parsed is not None:
            (po_lines if parsed[0] == "po" else invoice_lines).add(parsed[1])
    absent = {m.po_line for m in matches if m.status == "no-match"}
    open_po = po_lines - invoice_lines - absent
    extra = set() if matches and not open_po else invoice_lines - po_lines
    return Readiness(unconfirmed, sorted(open_po | extra), bool(po_lines))
