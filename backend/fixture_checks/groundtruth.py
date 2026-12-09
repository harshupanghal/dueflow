"""Ground-truth checks (BR3.1 to BR3.5). Pure: the parsed YAML and the pack's documents go in, findings out.

Findings name the position of an entry and the problem, never the text of a value, so a document's
content cannot reach an output (NFR12.1). Field keys appear in a finding only when they match the key
pattern, which holds no free text beyond a printed line reference.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping

SCENARIOS = frozenset(
    {
        "clean-match",
        "quantity-mismatch",
        "price-mismatch",
        "missing-document",
        "po-reference-or-expiry",
        "partial-delivery-split-or-partial-payment",
        "differing-descriptions-or-units",
        "conflicting-email",
    }
)
LANGUAGES = frozenset({"english", "hindi", "mixed"})
OUTCOMES = frozenset({"fail", "review", "cannot-determine"})
# Provisional rule names (functional-spec.md); U7 fixes the final list and the central controller renames.
RULE_NAMES = frozenset(
    {
        "PO_INVOICE_REFERENCE",
        "PO_INVOICE_QUANTITY",
        "PO_INVOICE_UNIT_PRICE",
        "PO_INVOICE_LINE_TOTAL",
        "PO_INVOICE_TOTAL",
        "INVOICE_DELIVERY_QUANTITY",
        "INVOICE_RECEIPT_QUANTITY",
        "ARITHMETIC_LINE_TOTAL",
        "ARITHMETIC_TAX",
        "ARITHMETIC_INVOICE_TOTAL",
        "DATE_PO_VALIDITY",
        "DATE_INVOICE_DELIVERY_ORDER",
        "REVIEW_PARTIAL_DELIVERY",
        "REVIEW_SPLIT_INVOICE",
        "REVIEW_PARTIAL_PAYMENT",
        "REVIEW_CREDIT_NOTE",
    }
)

# Field names of the extraction schema (C9) by role.
_PRICED_HEADER = (
    "invoiceNumber",
    "invoiceDate",
    "poReference",
    "poDate",
    "poValidTill",
    "supplierGstin",
    "buyerGstin",
    "currency",
    "paymentDueDate",
)
_PRICED_LINE = (
    "lineRef",
    "description",
    "unit",
    "quantity",
    "unitPrice",
    "lineTotal",
    "taxRate",
    "taxAmount",
)
_PRICED_TOTAL = ("taxableTotal", "taxTotal", "invoiceTotal")
HEADER_NAMES: dict[str, frozenset[str]] = {
    "po": frozenset(_PRICED_HEADER + _PRICED_TOTAL),
    "invoice": frozenset(_PRICED_HEADER + _PRICED_TOTAL),
    "delivery": frozenset({"deliveryDate", "challanNumber"}),
    "receipt": frozenset({"grnNumber", "receiptDate"}),
}
LINE_NAMES: dict[str, frozenset[str]] = {
    "po": frozenset(_PRICED_LINE),
    "invoice": frozenset(_PRICED_LINE),
    "delivery": frozenset({"lineRef", "deliveredQuantity"}),
    "receipt": frozenset({"lineRef", "receivedQuantity"}),
}

_HEADER_KEY = re.compile(r"(po|invoice|delivery|receipt)\.([A-Za-z]+)")
_LINE_KEY = re.compile(r"(po|invoice|delivery|receipt)\.line\.([^.\s]+)\.([A-Za-z]+)")
_TOP_KEYS = (
    "packId",
    "language",
    "scenario",
    "values",
    "expectedExceptions",
    "abstentionExpected",
    "writtenBy",
)
_VALUE_KEYS = ("fieldKey", "expected", "documentId", "page")
_EXCEPTION_KEYS = ("ruleId", "outcome", "citedSources")
_EXCEPTION_OPTIONAL = ("lineRef",)
_SOURCE_KEYS = ("documentId", "page")


def key_is_well_formed(key: str) -> bool:
    """True when ``key`` is ``<role>.<name>`` or ``<role>.line.<lineRef>.<name>`` with a C9 name."""
    header = _HEADER_KEY.fullmatch(key)
    if header is not None:
        return header.group(2) in HEADER_NAMES[header.group(1)]
    line = _LINE_KEY.fullmatch(key)
    return line is not None and line.group(3) in LINE_NAMES[line.group(1)]


def _is_page(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _shape(
    entry: Mapping[object, object], required: tuple[str, ...], optional: tuple[str, ...], where: str
) -> list[str]:
    findings = [f"{where}missing key: {name}" for name in required if name not in entry]
    findings += [
        f"{where}unknown key: {key}"
        for key in entry
        if isinstance(key, str) and key not in required and key not in optional
    ]
    return findings


def _check_source(
    documents: Mapping[str, int], document_id: object, page: object, where: str, prefix: str = ""
) -> list[str]:
    if not isinstance(document_id, str) or document_id not in documents:
        return [f"{where}{prefix}document not in the pack"]
    if not _is_page(page) or not 1 <= int(str(page)) <= documents[document_id]:
        return [f"{where}cited page does not exist"]
    return []


def _check_values(values: list[object], documents: Mapping[str, int]) -> list[str]:
    findings: list[str] = []
    seen: set[str] = set()
    for number, entry in enumerate(values, start=1):
        where = f"value {number}: "
        if not isinstance(entry, Mapping):
            findings.append(f"{where}not a mapping")
            continue
        findings += _shape(entry, _VALUE_KEYS, (), where)
        key = entry.get("fieldKey")
        if key is not None:
            if not isinstance(key, str) or (
                _HEADER_KEY.fullmatch(key) is None and _LINE_KEY.fullmatch(key) is None
            ):
                findings.append(f"{where}fieldKey is malformed")
            else:
                if not key_is_well_formed(key):
                    findings.append(f"{where}field name is not in the extraction schema")
                if key in seen:
                    findings.append(f"{where}duplicate fieldKey")
                seen.add(key)
        if "expected" in entry and not isinstance(entry["expected"], str):
            findings.append(f"{where}expected is not text")
        if "documentId" in entry and "page" in entry:
            findings += _check_source(documents, entry["documentId"], entry["page"], where)
    return findings


def _check_exception(entry: object, documents: Mapping[str, int], number: int) -> list[str]:
    where = f"exception {number}: "
    if not isinstance(entry, Mapping):
        return [f"{where}not a mapping"]
    findings = _shape(entry, _EXCEPTION_KEYS, _EXCEPTION_OPTIONAL, where)
    if "ruleId" in entry and not (
        isinstance(entry["ruleId"], str) and entry["ruleId"] in RULE_NAMES
    ):
        findings.append(f"{where}rule name is not in the rule set")
    if "outcome" in entry and not (
        isinstance(entry["outcome"], str) and entry["outcome"] in OUTCOMES
    ):
        findings.append(f"{where}outcome is not fail, review or cannot-determine")
    if "lineRef" in entry and not isinstance(entry["lineRef"], str):
        findings.append(f"{where}lineRef is not text")
    sources = entry.get("citedSources")
    if "citedSources" in entry and not isinstance(sources, list):
        findings.append(f"{where}citedSources is not a list")
    elif isinstance(sources, list):
        if not sources:
            findings.append(f"{where}no cited source")
        for position, source in enumerate(sources, start=1):
            if not isinstance(source, Mapping):
                findings.append(f"{where}cited source {position} is not a mapping")
                continue
            findings += _shape(source, _SOURCE_KEYS, (), f"{where}cited source {position}: ")
            if "documentId" in source and "page" in source:
                findings += _check_source(
                    documents, source["documentId"], source["page"], where, "cited "
                )
    return findings


def _check_abstentions(entries: list[object], values: object) -> list[str]:
    findings: list[str] = []
    value_keys = (
        {e.get("fieldKey") for e in values if isinstance(e, Mapping)}
        if isinstance(values, list)
        else set()
    )
    for number, key in enumerate(entries, start=1):
        where = f"abstention {number}: "
        if not isinstance(key, str):
            findings.append(f"{where}not text")
        elif _HEADER_KEY.fullmatch(key) is None and _LINE_KEY.fullmatch(key) is None:
            findings.append(f"{where}fieldKey is malformed")
        elif key in value_keys:
            findings.append(f"{where}also a value")
    return findings


def check_ground_truth(
    gt: object, *, pack_id: str, language: str, scenario: str, documents: Mapping[str, int]
) -> list[str]:
    """Check one parsed ``ground-truth.yaml`` against its pack. ``documents`` maps documentId to page count."""
    if not isinstance(gt, Mapping):
        return ["ground truth is not a mapping"]
    findings = _shape(gt, _TOP_KEYS, (), "")
    if "packId" in gt and gt["packId"] != pack_id:
        findings.append("packId differs from the folder")
    if "language" in gt and gt["language"] != language:
        findings.append("language differs from the index")
    if "scenario" in gt and gt["scenario"] != scenario:
        findings.append("scenario differs from the index")
    if "writtenBy" in gt and gt["writtenBy"] != "person":
        findings.append("writtenBy must be person")
    for name in ("values", "expectedExceptions", "abstentionExpected"):
        if name in gt and not isinstance(gt[name], list):
            findings.append(f"{name} is not a list")
    values = gt.get("values")
    if isinstance(values, list):
        findings += _check_values(values, documents)
    exceptions = gt.get("expectedExceptions")
    if isinstance(exceptions, list):
        for number, entry in enumerate(exceptions, start=1):
            findings += _check_exception(entry, documents, number)
        if scenario == "clean-match" and exceptions:
            findings.append("clean-match pack lists exceptions")
        if scenario != "clean-match" and not exceptions:
            findings.append("pack without exceptions is not a clean-match pack")
    abstentions = gt.get("abstentionExpected")
    if isinstance(abstentions, list):
        findings += _check_abstentions(abstentions, values)
    return findings


def check_completeness(printed_keys: Collection[str], gt: Mapping[str, object]) -> list[str]:
    """Every printed field is a value or an abstention, and no value names a field nobody prints (BR3.2)."""
    values = gt.get("values")
    value_keys = (
        {
            e["fieldKey"]
            for e in values
            if isinstance(e, Mapping) and isinstance(e.get("fieldKey"), str)
        }
        if isinstance(values, list)
        else set()
    )
    abstained = {k for k in _as_list(gt.get("abstentionExpected")) if isinstance(k, str)}
    findings: list[str] = []
    printed = set(printed_keys)
    for key in sorted(printed):
        if not key_is_well_formed(key):
            findings.append("printed field key is malformed")
        elif key not in value_keys and key not in abstained:
            findings.append(f"printed field has no value or abstention: {key}")
    for key in sorted(value_keys - printed):
        if not key_is_well_formed(key):
            findings.append("value key is malformed")
        else:
            findings.append(f"value for a field no document prints: {key}")
    return findings


def _as_list(value: object) -> list[object]:
    return value if isinstance(value, list) else []
