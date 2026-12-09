"""Exact decimal arithmetic for the packs (BR2.3, NFR7.1). Pure: plain values in, findings out.

Every amount is a ``Decimal``; there is no binary floating point anywhere in this module. The one
rounding rule is round half up to 2 decimals. Findings name the line index and the amounts, never the
raw text of a document (NFR12.1).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from decimal import ROUND_HALF_UP, Decimal

_PLAIN_DECIMAL = re.compile(r"[0-9]+(\.[0-9]+)?")
_CENT = Decimal("0.01")


class MoneyError(ValueError):
    """A printed amount is not a plain decimal. The message never contains the input."""


def parse_amount(text: str) -> Decimal:
    """Parse a plain non-negative decimal such as ``125.50``; no sign, grouping, exponent or spaces."""
    if _PLAIN_DECIMAL.fullmatch(text) is None:
        raise MoneyError("not a plain decimal")
    return Decimal(text)


def round_money(value: Decimal) -> Decimal:
    """Round half up to 2 decimals (the rule U7 documents)."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def line_total(quantity: Decimal, unit_price: Decimal) -> Decimal:
    return round_money(quantity * unit_price)


def tax_amount(total: Decimal, rate_percent: Decimal) -> Decimal:
    return round_money((total * rate_percent).scaleb(-2))  # exact division by 100


def totals(
    line_totals: Sequence[Decimal], tax_amounts: Sequence[Decimal]
) -> tuple[Decimal, Decimal, Decimal]:
    """Taxable total, tax total and invoice total from the per-line amounts."""
    taxable = round_money(sum(line_totals, Decimal("0")))
    tax = round_money(sum(tax_amounts, Decimal("0")))
    return taxable, tax, taxable + tax


_LINE_FIELDS = ("quantity", "unitPrice", "lineTotal", "taxRate", "taxAmount")
_TOTAL_FIELDS = ("taxableTotal", "taxTotal", "invoiceTotal")


def _parse_fields(
    values: Mapping[str, str], names: Sequence[str], where: str, findings: list[str]
) -> dict[str, Decimal] | None:
    parsed: dict[str, Decimal] = {}
    for name in names:
        raw = values.get(name)
        if raw is None:
            findings.append(f"{where}: {name} missing")
            continue
        try:
            parsed[name] = parse_amount(raw)
        except MoneyError:
            findings.append(f"{where}: {name} not a plain decimal")
    return parsed if len(parsed) == len(names) else None


def check_priced_document(
    lines: Sequence[Mapping[str, str]], printed_totals: Mapping[str, str]
) -> list[str]:
    """Recompute a priced document (PO or invoice) and list every place the printed amounts differ."""
    if not lines:
        return ["document has no lines"]
    findings: list[str] = []
    line_totals: list[Decimal] = []
    tax_amounts: list[Decimal] = []
    complete = True
    for index, line in enumerate(lines, start=1):
        where = f"line {index}"
        parsed = _parse_fields(line, _LINE_FIELDS, where, findings)
        if parsed is None:
            complete = False
            continue
        expected_total = line_total(parsed["quantity"], parsed["unitPrice"])
        if expected_total != parsed["lineTotal"]:
            findings.append(
                f"{where} line total printed {parsed['lineTotal']} expected {expected_total}"
            )
        expected_tax = tax_amount(parsed["lineTotal"], parsed["taxRate"])
        if expected_tax != parsed["taxAmount"]:
            findings.append(
                f"{where} tax amount printed {parsed['taxAmount']} expected {expected_tax}"
            )
        line_totals.append(parsed["lineTotal"])
        tax_amounts.append(parsed["taxAmount"])
    printed = _parse_fields(printed_totals, _TOTAL_FIELDS, "totals", findings)
    if printed is None or not complete:
        return findings
    taxable, tax, total = totals(line_totals, tax_amounts)
    for label, key, expected in (
        ("taxable total", "taxableTotal", taxable),
        ("tax total", "taxTotal", tax),
        ("invoice total", "invoiceTotal", total),
    ):
        if printed[key] != expected:
            findings.append(f"{label} printed {printed[key]} expected {expected}")
    return findings
