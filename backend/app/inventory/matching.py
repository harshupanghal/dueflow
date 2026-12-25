"""Which customer order a row of a work list is about: pure rules (no AI, no I/O).

A row names the buyer's order number, which two buyers may both use. When it fits more than one
order the row is left unmatched and said so; nothing is picked.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from app.procurement.line_file import item_key as text_key


@dataclass(frozen=True)
class KnownOrder:
    order_id: str
    reference: str
    buyer_name: str


@dataclass(frozen=True)
class Match:
    order_id: str | None
    problem: str | None = None  # no-order | several-orders


def match_order(reference: str, buyer: str | None, orders: Iterable[KnownOrder]) -> Match:
    fits = [
        o.order_id
        for o in orders
        if text_key(o.reference) == text_key(reference)
        and (buyer is None or text_key(o.buyer_name) == text_key(buyer))
    ]
    if len(fits) == 1:
        return Match(fits[0])
    return Match(None, "several-orders" if fits else "no-order")
