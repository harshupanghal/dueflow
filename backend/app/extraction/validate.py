"""Checks on the provider's answer before anything is stored (BR3.3, BR3.4, R-02, R-03). Pure."""

from __future__ import annotations

import re

from app.extraction.provider import AiError, ExtractionOutput, RawValue
from app.rules import fields

# document type -> field-key role. Documents of other types are not read.
ROLE_OF = {
    "po": "po",
    "invoice": "invoice",
    "delivery-evidence": "delivery",
    "buyer-receipt": "receipt",
    "buyer-email": "email",
}
_SPACE = re.compile(r"\s+")
_NUMBER_TOKEN = re.compile(r"\d+(?:,\d{2,3})*(?:\.\d+)?")  # western or Indian digit grouping


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text).strip().lower()


def _quote_states_value(key: str, stored: str, raw_value: str, quote: str) -> bool:
    """True only if the quote states the value as a whole token (R-02, BR3.3).

    A number must equal one whole number in the quote: ``10`` is not found in "Quantity 100",
    ``5`` is not found in "2025" or "12.5". Any other value must not touch a letter, digit or
    hyphen on either side.
    """
    parsed = fields.parse_key(key)
    assert parsed is not None
    if parsed[3] == "claim-payment":
        return (
            True  # a judgement, not a figure: the quoted words are shown to the person who decides
        )
    if parsed[3] not in ("quantity", "money", "rate", "claim-quantity"):
        pattern = rf"(?<![0-9a-z\-]){re.escape(_norm(raw_value))}(?![0-9a-z\-])"
        return re.search(pattern, quote) is not None
    for token in _NUMBER_TOKEN.findall(quote):
        try:
            if fields.canonical_value(key, token.replace(",", "")) == stored:
                return True
        except fields.FieldError:
            continue
    return False


def validate(
    role: str, output: ExtractionOutput, pages: list[str], page_count: int
) -> list[tuple[str, RawValue | None]]:
    """(field key, value or None) per accepted key; None means unresolved. Unknown keys are invalid output."""
    result: dict[str, RawValue | None] = {}
    for value in output.values:
        key = f"{role}.{value.field_key}"
        if not fields.is_known(key) or key in result:
            raise AiError("invalid_output")
        if (
            not 1 <= value.page <= page_count
            or not 1 <= len(value.quoted_text) <= 500
            or len(value.raw_value) > 60
        ):
            raise AiError("invalid_output")
        try:
            stored = fields.canonical_value(key, value.raw_value)
        except fields.FieldError:  # a value that fails the field rules is not stored as fact
            result[key] = None
            continue
        quote = _norm(value.quoted_text)
        # Traceable only if the quote is on the cited page AND the quote states the value.
        traceable = quote in _norm(pages[value.page - 1]) and _quote_states_value(
            key, stored, value.raw_value, quote
        )
        result[key] = (
            RawValue(key, stored, value.page, value.quoted_text, value.confidence)
            if traceable
            else None
        )
    for unresolved in output.unresolved:
        key = f"{role}.{unresolved}"
        if not fields.is_known(key):
            raise AiError("invalid_output")
        result.setdefault(key, None)
    return list(result.items())


def add_omitted_required(batches: list[tuple[str, list[tuple[str, RawValue | None]]]]) -> None:
    """R-03, BR3.4: a required key the provider left out is stored ``unresolved``, never guessed.

    PO and invoice must each have ``poReference``; every line field and total that either of them
    reports is required in both. Placeholders for unreadable lines have no counterpart.
    """
    refs: set[str] = set()
    line_names = {"quantity"}
    totals: set[str] = set()
    for role, values in batches:
        for key, _ in values:
            parsed = fields.parse_key(key)
            if parsed is None or role not in ("po", "invoice"):
                continue
            _, ref, name, kind = parsed
            if ref is None:
                if kind == "money":
                    totals.add(name)
            elif not ref.startswith("unreadable-"):
                refs.add(ref)
                line_names.add(name)
    for role, values in batches:
        if role not in ("po", "invoice"):
            continue
        required = [f"{role}.poReference", *(f"{role}.{name}" for name in sorted(totals))]
        required += [
            f"{role}.line.{ref}.{name}" for ref in sorted(refs) for name in sorted(line_names)
        ]
        present = {key for key, _ in values}
        values.extend((key, None) for key in required if key not in present)
