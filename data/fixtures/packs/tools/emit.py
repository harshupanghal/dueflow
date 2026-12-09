"""Ground-truth and index emitters (BR3.1 to BR3.5, NFR2.6).

Expected values are read off the document layout (what is printed), not off any model output. A field
that a stain makes unreadable is listed as an abstention and has no value (BR3.5). The index lists the
documents with their hashes separately from ``ground-truth.yaml`` (NFR2.6).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import layout
import yaml
from packdefs import Pack

from fixture_checks import readers

ROLE_TO_TYPE = {
    "po": "po",
    "invoice": "invoice",
    "delivery": "delivery-evidence",
    "receipt": "buyer-receipt",
    "email": "buyer-email",
    "csv": "lines-csv",
}
ROLES_WITH_VALUES = ("po", "invoice", "delivery", "receipt")


def printed_values(pack: Pack) -> list[dict[str, Any]]:
    """Every field the documents of the pack print, in document order (BR3.2), without abstained fields."""
    values: list[dict[str, Any]] = []
    for doc in pack.docs:
        if doc.role not in ROLES_WITH_VALUES:
            continue
        parsed = readers.parse_document_text("\n".join(layout.document_lines(pack, doc)))
        for key in readers.printed_field_keys(doc.role, parsed):
            if key in pack.abstentions:
                continue
            values.append(
                {
                    "fieldKey": key,
                    "expected": _lookup(doc.role, key, parsed),
                    "documentId": doc.name,
                    "page": 1,
                }
            )
    return values


def _lookup(role: str, key: str, parsed: Mapping[str, Any]) -> str:
    rest = key[len(role) + 1 :]
    if rest.startswith("line."):
        ref, _, name = rest[len("line.") :].rpartition(".")
        line = next(entry for entry in parsed["lines"] if entry["lineRef"] == ref)
        return str(line[name])
    return str(parsed["fields"][rest])


def ground_truth(pack: Pack) -> dict[str, Any]:
    exceptions = []
    for exc in pack.exceptions:
        entry: dict[str, Any] = {"ruleId": exc.rule, "outcome": exc.outcome}
        if exc.line_ref is not None:
            entry["lineRef"] = exc.line_ref
        entry["citedSources"] = [{"documentId": s.document, "page": s.page} for s in exc.sources]
        exceptions.append(entry)
    return {
        "packId": pack.pack_id,
        "language": pack.language,
        "scenario": pack.scenario,
        "values": printed_values(pack),
        "expectedExceptions": exceptions,
        "abstentionExpected": list(pack.abstentions),
        "writtenBy": "person",
    }


def dump_yaml(data: Any) -> bytes:
    text: str = yaml.safe_dump(
        data, sort_keys=False, allow_unicode=True, default_flow_style=False, width=120
    )
    return text.encode("utf-8")
