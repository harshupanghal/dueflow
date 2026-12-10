"""The rule set (FR8) as a pure function over current field values.

A rule runs only when the case holds a field it reads (a row, even an unresolved one), so a
quantity-only case gets the quantity rule alone. A missing input gives ``cannot-determine``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal

from app.rules import money
from app.rules.fields import parse_key
from app.rules.po_invoice_quantity import LineInput, LineResult, evaluate

Values = Mapping[str, str | None]
Outcome = tuple[bool, dict[str, str]]  # (passed, compared values)

# rule -> the keys it reads; "{r}" is the line reference.
_INPUTS: dict[str, tuple[str, ...]] = {
    "PO_INVOICE_REFERENCE": ("invoice.poReference", "po.poReference"),
    "DATE_PO_VALIDITY": ("invoice.invoiceDate", "po.poValidTill"),
    "PO_INVOICE_TOTAL": ("invoice.invoiceTotal", "po.invoiceTotal"),
    "INVOICE_TOTAL_ARITHMETIC": (
        "invoice.invoiceTotal",
        "invoice.taxTotal",
        "invoice.taxableTotal",
    ),
    "PO_INVOICE_QUANTITY": ("invoice.line.{r}.quantity", "po.line.{r}.quantity"),
    "PO_INVOICE_UNIT_PRICE": ("invoice.line.{r}.unitPrice", "po.line.{r}.unitPrice"),
    "PO_INVOICE_LINE_TOTAL": ("invoice.line.{r}.lineTotal", "po.line.{r}.lineTotal"),
    "INVOICE_LINE_ARITHMETIC": (
        "invoice.line.{r}.quantity",
        "invoice.line.{r}.unitPrice",
        "invoice.line.{r}.lineTotal",
        "invoice.line.{r}.taxRate",
        "invoice.line.{r}.taxAmount",
    ),
    "INVOICE_DELIVERY_QUANTITY": (
        "invoice.line.{r}.quantity",
        "delivery.line.{r}.deliveredQuantity",
    ),
    "INVOICE_RECEIPT_QUANTITY": ("invoice.line.{r}.quantity", "receipt.line.{r}.receivedQuantity"),
    # The delivery figure alone is cited: a receipt may be absent.
    "REVIEW_PARTIAL_DELIVERY": (
        "invoice.line.{r}.quantity",
        "delivery.line.{r}.deliveredQuantity",
    ),
    "REVIEW_PARTIAL_PAYMENT": ("email.paymentClaim",),
    # Not a rule of its own: what INVOICE_RECEIPT_QUANTITY cites when the email disagrees.
    "EMAIL_CONFLICT": ("receipt.line.{r}.receivedQuantity", "email.receivedQuantity"),
}


DELIVERY_DOCUMENT = "delivery-challan"


def input_keys(rule_id: str, line_ref: str | None) -> list[str]:
    return [key.format(r=line_ref) for key in _INPUTS[rule_id]]


def _difference(left: str, right: str) -> str:
    return format(Decimal(left) - Decimal(right), "f")


def _same_text(a: list[str]) -> Outcome:
    return a[0] == a[1], {"invoiceValue": a[0], "poValue": a[1]}


def _same_number(left: str, right: str) -> Callable[[list[str]], Outcome]:
    def compare(a: list[str]) -> Outcome:
        shown = {left: a[0], right: a[1], "difference": _difference(a[0], a[1])}
        return Decimal(a[0]) == Decimal(a[1]), shown

    return compare


def _validity(a: list[str]) -> Outcome:
    passed = date.fromisoformat(a[0]) <= date.fromisoformat(a[1])
    return passed, {"invoiceDate": a[0], "poValidTill": a[1]}


def _line_arithmetic(a: list[str]) -> Outcome:
    quantity, price, total, rate, tax = (Decimal(x) for x in a)
    expected_total = money.line_total(quantity, price)
    expected_tax = money.tax_amount(expected_total, rate)
    shown = {
        "statedLineTotal": a[2],
        "expectedLineTotal": f"{expected_total:.2f}",
        "statedTaxAmount": a[4],
        "expectedTaxAmount": f"{expected_tax:.2f}",
    }
    return total == expected_total and tax == expected_tax, shown


def _total_arithmetic(line_totals: list[str], taxes: list[str]) -> Callable[[list[str]], Outcome]:
    def compare(a: list[str]) -> Outcome:
        grand, tax, taxable = (Decimal(x) for x in a)
        expected_taxable = sum((Decimal(x) for x in line_totals), Decimal("0"))
        expected_tax = sum((Decimal(x) for x in taxes), Decimal("0"))
        expected = expected_taxable + expected_tax
        passed = (grand, tax, taxable) == (expected, expected_tax, expected_taxable)
        return passed, {"statedInvoiceTotal": a[0], "expectedInvoiceTotal": f"{expected:.2f}"}

    return compare


def _run(
    values: Values, rule_id: str, line_ref: str | None, compare: Callable[[list[str]], Outcome]
) -> LineResult:
    keys = input_keys(rule_id, line_ref)
    found = [(key, values.get(key)) for key in keys]
    missing = [key for key, value in found if value is None]
    if missing:
        return LineResult(rule_id, line_ref or "", "cannot-determine", {}, missing)
    passed, shown = compare([value for _, value in found if value is not None])
    return LineResult(rule_id, line_ref or "", "pass" if passed else "fail", shown, [])


def _has(values: Values, rule_id: str, line_ref: str | None = None) -> bool:
    return any(key in values for key in input_keys(rule_id, line_ref))


def _line_refs(values: Values) -> list[str]:
    parsed = (parse_key(key) for key in values)
    return sorted({p[1] for p in parsed if p and p[1] is not None and p[0] in ("po", "invoice")})


def _is_partial(values: Values, ref: str, supplied: LineResult) -> bool:
    """FR8.6: the invoice agrees with the PO but less was supplied. A person decides, not a rule."""
    invoiced = values.get(f"invoice.line.{ref}.quantity")
    ordered = values.get(f"po.line.{ref}.quantity")
    difference = supplied.compared_values.get("difference")
    if invoiced is None or ordered is None or difference is None:
        return False
    return Decimal(invoiced) == Decimal(ordered) and Decimal(difference) > 0


def _supply_results(values: Values, ref: str) -> list[LineResult]:
    """Delivery and receipt checks of one line; a short supply is flagged once for review."""
    results: list[LineResult] = []
    partial: list[LineResult] = []
    for rule, key, label in (
        ("INVOICE_DELIVERY_QUANTITY", "delivery.line.{r}.deliveredQuantity", "deliveredQuantity"),
        ("INVOICE_RECEIPT_QUANTITY", "receipt.line.{r}.receivedQuantity", "receivedQuantity"),
    ):
        if key.format(r=ref) not in values:
            continue
        result = _run(values, rule, ref, _same_number("invoiceQuantity", label))
        (partial if _is_partial(values, ref, result) else results).append(result)
    if partial:
        shown = {name: v for r in partial for name, v in r.compared_values.items()}
        results.append(LineResult("REVIEW_PARTIAL_DELIVERY", ref, "review", shown, []))
    return results


def _email_conflict(values: Values, refs: list[str], results: list[LineResult]) -> None:
    """The buyer's email and the goods receipt disagree: neither is trusted over the other.

    The email names no line, so this applies only to a one-line invoice.
    """
    claimed = values.get("email.receivedQuantity")
    if claimed is None or claimed == "none" or len(refs) != 1:
        return
    received = values.get(f"receipt.line.{refs[0]}.receivedQuantity")
    if received is None or Decimal(received) == Decimal(claimed):
        return
    shown = {"receivedQuantity": received, "emailQuantity": claimed}
    unsure = LineResult("INVOICE_RECEIPT_QUANTITY", refs[0], "cannot-determine", shown, [])
    results[:] = [
        r for r in results if (r.rule_id, r.line_ref) != ("INVOICE_RECEIPT_QUANTITY", refs[0])
    ]
    results.append(unsure)


def evaluate_all(values: Values) -> list[LineResult]:
    """Every applicable result, in a fixed order. ``line_ref`` is "" for a document-level rule."""
    refs = _line_refs(values)
    quantity_lines = [
        LineInput(r, values.get(f"po.line.{r}.quantity"), values.get(f"invoice.line.{r}.quantity"))
        for r in refs
    ]
    results = evaluate(quantity_lines)
    document_rules = [
        ("PO_INVOICE_REFERENCE", _same_text),
        ("DATE_PO_VALIDITY", _validity),
        ("PO_INVOICE_TOTAL", _same_number("invoiceValue", "poValue")),
    ]
    results += [_run(values, rule, None, fn) for rule, fn in document_rules if _has(values, rule)]
    if "invoice.invoiceTotal" in values:
        totals = [values.get(f"invoice.line.{r}.lineTotal") for r in refs]
        taxes = [values.get(f"invoice.line.{r}.taxAmount") for r in refs]
        absent = [
            f"invoice.line.{r}.{name}"
            for r, total, tax in zip(refs, totals, taxes, strict=True)
            for name, value in (("lineTotal", total), ("taxAmount", tax))
            if value is None
        ]
        if absent:
            results.append(
                LineResult("INVOICE_TOTAL_ARITHMETIC", "", "cannot-determine", {}, absent)
            )
        else:
            compare = _total_arithmetic(
                [t for t in totals if t is not None], [t for t in taxes if t is not None]
            )
            results.append(_run(values, "INVOICE_TOTAL_ARITHMETIC", None, compare))
    full_read = any(
        f"invoice.line.{r}.{name}" in values for r in refs for name in ("unitPrice", "lineTotal")
    )
    for ref in refs:
        if f"invoice.line.{ref}.unitPrice" in values or f"po.line.{ref}.unitPrice" in values:
            results.append(
                _run(
                    values,
                    "PO_INVOICE_UNIT_PRICE",
                    ref,
                    _same_number("invoiceValue", "poValue"),
                )
            )
        if f"invoice.line.{ref}.lineTotal" in values or f"po.line.{ref}.lineTotal" in values:
            results.append(
                _run(values, "PO_INVOICE_LINE_TOTAL", ref, _same_number("invoiceValue", "poValue"))
            )
        if f"invoice.line.{ref}.lineTotal" in values:
            results.append(_run(values, "INVOICE_LINE_ARITHMETIC", ref, _line_arithmetic))
        results += _supply_results(values, ref)
    _email_conflict(values, refs, results)
    if values.get("email.paymentClaim") == "partial":
        shown = {"paymentClaim": "partial"}
        results.append(LineResult("REVIEW_PARTIAL_PAYMENT", "", "review", shown, []))
    has_delivery = any(key.startswith("delivery.") for key in values)
    if full_read and not has_delivery:  # one result for the case: the document itself is missing
        results.append(
            LineResult("INVOICE_DELIVERY_QUANTITY", "", "cannot-determine", {}, [DELIVERY_DOCUMENT])
        )
    return results
