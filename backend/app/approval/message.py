"""The wording of a drafted message: fixed code over cited statements, never a model (BR7.1)."""

from __future__ import annotations


def _only_quantity(rule_ids: set[str]) -> bool:
    return all(rule.endswith("QUANTITY") for rule in rule_ids)


def subject(po_reference: str, rule_ids: set[str]) -> str:
    topic = "quantity differs" if _only_quantity(rule_ids) else "invoice differences"
    return f"Query on {po_reference}: {topic}"[:200]


def body(statements: list[str], rule_ids: set[str]) -> str:
    ask = "quantity" if _only_quantity(rule_ids) else "details"
    return ("\n".join(statements) + f"\nPlease confirm the correct {ask}.")[:10000]
