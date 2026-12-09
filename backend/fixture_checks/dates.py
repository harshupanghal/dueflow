"""Date rules of a pack (BR2.4). Pure: dates arrive as text, findings leave as text.

The payment due date is printed as written and is not calculated, so it is not checked here beyond being
a real date where a pack prints one (the caller passes it only when it needs that).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date

PO_AFTER_VALIDITY = "po-after-validity"
INVOICE_BEFORE_PO = "invoice-before-po"
DELIVERY_AFTER_INVOICE = "delivery-after-invoice"
INVOICE_AFTER_VALIDITY = "invoice-after-validity"

_ISO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_REQUIRED = ("poDate", "poValidTill", "invoiceDate", "deliveryDate")


class DateError(ValueError):
    """A printed date is not an ISO 8601 calendar date. The message never contains the input."""


def parse_date(text: str) -> date:
    match = _ISO.fullmatch(text)
    if match is None:
        raise DateError("not an ISO 8601 date")
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError as error:
        raise DateError("not a real calendar date") from error


def check_pack_dates(
    values: Mapping[str, str],
    allowed_defects: frozenset[str] = frozenset(),
    optional: frozenset[str] = frozenset(),
) -> list[str]:
    """Check the date order of one pack.

    ``values`` maps poDate, poValidTill, invoiceDate and deliveryDate to printed text. ``allowed_defects``
    names the order the scenario breaks on purpose (pk05); ``optional`` names dates a pack may leave out.
    """
    findings: list[str] = []
    parsed: dict[str, date] = {}
    for name in _REQUIRED:
        raw = values.get(name)
        if raw is None:
            if name not in optional:
                findings.append(f"{name} missing")
            continue
        try:
            parsed[name] = parse_date(raw)
        except DateError:
            findings.append(f"{name} is not a real calendar date")
    po, valid, invoice, delivery = (parsed.get(n) for n in _REQUIRED)
    if po and valid and po > valid and PO_AFTER_VALIDITY not in allowed_defects:
        findings.append("po date is after its valid-till date")
    if po and invoice and invoice < po and INVOICE_BEFORE_PO not in allowed_defects:
        findings.append("invoice date is before the PO date")
    if (
        invoice
        and delivery
        and delivery > invoice
        and DELIVERY_AFTER_INVOICE not in allowed_defects
    ):
        findings.append("delivery date is after the invoice date")
    if valid and invoice and invoice > valid and INVOICE_AFTER_VALIDITY not in allowed_defects:
        findings.append("invoice date is after the PO valid-till date")
    return findings
