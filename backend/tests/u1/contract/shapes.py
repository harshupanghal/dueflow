"""A small checker that a live response body has the shape C1 promises (required keys, types, enums)."""

from __future__ import annotations

from typing import Any

from tests.u1.contract.test_contract import _contract

_SCHEMAS: dict[str, Any] = _contract()["components"]["schemas"]
_TYPES = {
    "string": str,
    "integer": int,
    "boolean": bool,
    "number": (int, float),
    "array": list,
    "object": dict,
}


def _resolve(schema: dict[str, Any]) -> dict[str, Any]:
    if "$ref" in schema:
        return _resolve(_SCHEMAS[schema["$ref"].rsplit("/", 1)[-1]])
    if "allOf" in schema:
        merged: dict[str, Any] = {"type": "object", "properties": {}, "required": []}
        for part in schema["allOf"]:
            resolved = _resolve(part)
            merged["properties"].update(resolved.get("properties", {}))
            merged["required"] += resolved.get("required", [])
        return merged
    return schema


def check(value: Any, schema: dict[str, Any], where: str = "$") -> list[str]:
    """Problems found (empty when the value matches the schema)."""
    schema = _resolve(schema)
    if value is None:
        return [] if schema.get("nullable") else [f"{where}: null is not allowed"]
    kind = schema.get("type")
    if kind and kind in _TYPES:
        if kind == "integer" and isinstance(value, bool) or not isinstance(value, _TYPES[kind]):
            return [f"{where}: expected {kind}, got {type(value).__name__}"]
    problems: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        problems.append(f"{where}: {value!r} not in {schema['enum']}")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                problems.append(f"{where}: missing required {key}")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                problems += check(value[key], sub, f"{where}.{key}")
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            problems += check(item, schema["items"], f"{where}[{index}]")
    return problems


def assert_shape(value: Any, schema_name: str) -> None:
    problems = check(value, {"$ref": f"#/components/schemas/{schema_name}"})
    assert not problems, f"{schema_name} does not match C1: {problems}"
