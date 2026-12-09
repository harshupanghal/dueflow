"""The text of each document, line by line (BR2.1 to BR2.3).

One layout feeds every renderer (text PDF, scanned PDF, PNG, CSV, email text) and the ground-truth
emitter, so what is drawn is what the expected values say. Labels and column names come from
``fixture_checks.readers`` so that the checks parse exactly what is written here.
"""

from __future__ import annotations

import csv
import io
from decimal import Decimal

import money
from packdefs import Doc, Line, Pack

from fixture_checks.identifiers import MARKER
from fixture_checks.readers import CELL_SEPARATOR

PRICED_HEADER = CELL_SEPARATOR.join(
    [
        "Line",
        "Description",
        "Unit",
        "Quantity",
        "Unit Price",
        "Line Total",
        "Tax Rate",
        "Tax Amount",
    ]
)


def priced_amounts(
    lines: tuple[Line, ...],
) -> tuple[list[tuple[Decimal, Decimal]], tuple[Decimal, Decimal, Decimal]]:
    """Per-line (total, tax) and the (taxable, tax, grand) totals, all exact decimals."""
    per_line = []
    for line in lines:
        total = money.line_total(line.quantity, line.unit_price)
        per_line.append((total, money.line_tax(total, line.tax_rate)))
    grand = money.totals([t for t, _ in per_line], [x for _, x in per_line])
    return per_line, grand


def _priced_rows(lines: tuple[Line, ...]) -> list[str]:
    per_line, (taxable, tax, grand) = priced_amounts(lines)
    rows = []
    for line, (total, line_tax) in zip(lines, per_line, strict=True):
        cells = [
            line.ref,
            line.description,
            line.unit,
            line.quantity,
            money.fmt(money.dec(line.unit_price)),
            money.fmt(total),
            line.tax_rate,
            money.fmt(line_tax),
        ]
        rows.append(CELL_SEPARATOR.join(cells))
    rows += [
        f"Taxable Total: {money.fmt(taxable)}",
        f"Tax Total: {money.fmt(tax)}",
        f"Grand Total: {money.fmt(grand)}",
    ]
    return rows


def _parties(pack: Pack) -> list[str]:
    return [
        f"Supplier: {pack.supplier}",
        f"Buyer: {pack.buyer}",
        f"Supplier GSTIN: {pack.supplier_gstin}",
        f"Buyer GSTIN: {pack.buyer_gstin}",
    ]


def _po_lines(pack: Pack) -> list[str]:
    return [
        MARKER,
        "PURCHASE ORDER",
        *_parties(pack),
        f"PO Reference: {pack.po_ref}",
        f"PO Date: {pack.po_date}",
        f"PO Valid Till: {pack.po_valid_till}",
        "Currency: INR",
        PRICED_HEADER,
        *_priced_rows(pack.po_lines),
        MARKER,
    ]


def _invoice_lines(pack: Pack) -> list[str]:
    return [
        MARKER,
        "TAX INVOICE",
        *_parties(pack),
        f"Invoice Number: {pack.invoice_no}",
        f"Invoice Date: {pack.invoice_date}",
        f"PO Reference: {pack.printed_invoice_po_ref}",
        "Currency: INR",
        f"Payment Due: {pack.payment_due}",
        PRICED_HEADER,
        *_priced_rows(pack.invoice_lines),
        MARKER,
    ]


def _quantity_rows(column: str, quantities: tuple[tuple[str, str], ...]) -> list[str]:
    return [
        CELL_SEPARATOR.join(["Line", column]),
        *[CELL_SEPARATOR.join(pair) for pair in quantities],
    ]


def _delivery_lines(pack: Pack) -> list[str]:
    return [
        MARKER,
        "DELIVERY CHALLAN",
        f"Supplier: {pack.supplier}",
        f"Buyer: {pack.buyer}",
        f"Challan Number: {pack.challan_no}",
        f"Delivery Date: {pack.delivery_date}",
        *_quantity_rows("Delivered Quantity", pack.delivered),
        *[f"Remarks: {r}" for r in pack.delivery_remarks],
        MARKER,
    ]


def _receipt_lines(pack: Pack) -> list[str]:
    return [
        MARKER,
        "GOODS RECEIPT NOTE",
        f"Supplier: {pack.supplier}",
        f"Buyer: {pack.buyer}",
        f"GRN Number: {pack.grn_no}",
        f"Receipt Date: {pack.receipt_date}",
        *_quantity_rows("Received Quantity", pack.received),
        *[f"Remarks: {r}" for r in pack.receipt_remarks],
        MARKER,
    ]


def _email_lines(pack: Pack) -> list[str]:
    return [
        MARKER,
        "From: accounts@buyer.example",
        "To: ar@supplier.example.com",
        f"Subject: {pack.email_subject}",
        f"Date: {pack.delivery_date}",
        "",
        *pack.email_body,
    ]


def _csv_lines(pack: Pack) -> list[str]:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["lineRef", "description", "unit", "quantity", "unitPrice", "lineTotal"])
    for line in pack.po_lines:
        total = money.line_total(line.quantity, line.unit_price)
        writer.writerow(
            [
                line.ref,
                line.description,
                line.unit,
                line.quantity,
                money.fmt(money.dec(line.unit_price)),
                money.fmt(total),
            ]
        )
    return [MARKER, *buffer.getvalue().splitlines()]


_BUILDERS = {
    "po": _po_lines,
    "invoice": _invoice_lines,
    "delivery": _delivery_lines,
    "receipt": _receipt_lines,
    "email": _email_lines,
    "csv": _csv_lines,
}


def document_lines(pack: Pack, doc: Doc) -> list[str]:
    """Every line of one document, marker lines included."""
    return _BUILDERS[doc.role](pack)


def document_text(pack: Pack, doc: Doc) -> str:
    return "\n".join(document_lines(pack, doc)) + "\n"
