"""How one supplier's quoted price for each item moved: pure money rules (no AI, no I/O).

Each quotation is compared with the same supplier's previous one for the same item and unit. The
quantity is kept beside the price, since a larger quantity often explains a lower price.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.procurement.line_file import PricedLine

_TENTH = Decimal("0.1")


@dataclass(frozen=True)
class DatedQuote:
    quotation_id: str
    quoted_on: date
    lines: Sequence[PricedLine]


@dataclass(frozen=True)
class PricePoint:
    quotation_id: str
    quoted_on: date
    line: PricedLine
    change: Decimal | None  # against the previous quotation in the same unit
    change_percent: Decimal | None  # half-up to 1 place


@dataclass(frozen=True)
class ItemHistory:
    code: str
    points: list[PricePoint]  # newest first


def _point(quote: DatedQuote, line: PricedLine, previous: Decimal | None) -> PricePoint:
    change = percent = None
    if previous is not None:
        change = line.unit_price - previous
        percent = (change * 100 / previous).quantize(_TENTH, rounding=ROUND_HALF_UP)
    return PricePoint(quote.quotation_id, quote.quoted_on, line, change, percent)


def price_history(quotes: Sequence[DatedQuote]) -> list[ItemHistory]:
    points: dict[str, list[PricePoint]] = {}
    last_price: dict[tuple[str, str | None], Decimal] = {}
    for quote in sorted(quotes, key=lambda q: q.quoted_on):
        for line in quote.lines:
            basis = (line.key, line.unit)
            points.setdefault(line.key, []).insert(0, _point(quote, line, last_price.get(basis)))
            last_price[basis] = line.unit_price
    return [ItemHistory(points[key][0].line.code, points[key]) for key in sorted(points)]
