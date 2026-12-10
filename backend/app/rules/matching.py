"""Apply confirmed line matches to values before the rules read them (FR8.5): pure, no I/O.

Rules pair lines by line reference. A confirmed match renames the invoice and delivery keys to the
PO line's reference; ``back`` remembers the printed key, so evidence still cites the real document.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.rules.fields import parse_key


@dataclass(frozen=True)
class Match:
    po_line: str
    invoice_line: str | None
    delivery_line: str | None
    status: str  # confirmed | no-match


@dataclass(frozen=True)
class Mapped:
    values: dict[str, str | None]
    back: dict[str, str]  # renamed key -> key as stored
    dropped: frozenset[str] = frozenset()  # blanks a decision made meaningless

    def original(self, key: str) -> str:
        return self.back.get(key, key)


def apply(values: Mapping[str, str | None], matches: Sequence[Match]) -> Mapped:
    invoice = {m.invoice_line: m.po_line for m in matches if m.invoice_line}
    supply = {m.delivery_line: m.po_line for m in matches if m.delivery_line}
    decided = {m.po_line for m in matches}
    resupplied = {m.po_line for m in matches if m.delivery_line}
    renames = {
        "invoice": (invoice, decided),
        "delivery": (supply, resupplied),
        "receipt": (supply, resupplied),
    }
    paired = set(invoice) | set(supply)
    filled = set()
    for key, value in values.items():
        parsed = parse_key(key)
        if parsed and value is not None:
            filled.add((parsed[0], parsed[1]))
    dropped: set[str] = set()
    out: dict[str, str | None] = {}
    back: dict[str, str] = {}
    for key, value in values.items():
        parsed = parse_key(key)
        new_key = key
        if parsed and parsed[1] is not None and (parsed[0], parsed[1]) not in filled:
            # Extraction leaves a blank line under each number the other document used.
            role, ref = parsed[0], parsed[1]
            targets, taken = renames.get(role, ({}, set()))
            stray = (
                ref in paired and ref not in decided
                if role == "po"
                else (ref in taken and ref not in targets)
            )
            if stray:
                dropped.add(key)
                continue
        if parsed and parsed[1] is not None and parsed[0] in renames:
            role, ref, name = parsed[0], str(parsed[1]), parsed[2]
            targets, taken = renames[role]
            # A line whose own number now belongs to another pairing must not slip back into it.
            target = targets.get(ref) or (f"{ref} (unmatched)" if ref in taken else ref)
            new_key = f"{role}.line.{target}.{name}"
        out[new_key] = value
        if new_key != key:
            back[new_key] = key
    return Mapped(out, back, frozenset(dropped))
