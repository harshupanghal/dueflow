"""Compare supplier quotations item by item: pure money rules (no AI, no I/O).

It states facts and gaps, never which supplier to choose. A price or total is marked lowest only
among quotations that are still valid and like for like: same item, same unit, same quantity (and,
for a total, every item quoted with tax and freight stated). Anything not stated is reported as
unknown, never taken as zero. Line totals are half-up to 2 places (``docs/quality/rounding-rule.md``).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.procurement.line_file import PricedLine
from app.rules.money import line_total, tax_amount

_ZERO = Decimal("0.00")


@dataclass(frozen=True)
class Quote:
    quotation_id: str
    lines: Sequence[PricedLine]
    freight: Decimal | None
    valid_until: date | None


@dataclass(frozen=True)
class Cell:
    line: PricedLine
    total: Decimal
    lowest: bool


@dataclass(frozen=True)
class ItemRow:
    code: str
    description: str | None
    cells: dict[str, Cell]  # by quotation; a quotation without the item is absent
    issues: tuple[str, ...]  # not-quoted-by-all | unit-differs | quantity-differs


@dataclass(frozen=True)
class Totals:
    goods: Decimal
    tax: Decimal | None
    total: Decimal | None
    unknowns: tuple[str, ...]  # tax | freight
    missing_items: int
    expired: bool
    lowest: bool


@dataclass(frozen=True)
class Comparison:
    rows: list[ItemRow]
    totals: dict[str, Totals]


def _issues(lines: Sequence[PricedLine | None]) -> tuple[str, ...]:
    quoted = [line for line in lines if line is not None]
    found = []
    if len(quoted) < len(lines):
        found.append("not-quoted-by-all")
    if len({line.unit for line in quoted}) > 1:
        found.append("unit-differs")
    if len({line.quantity for line in quoted}) > 1:
        found.append("quantity-differs")
    return tuple(found)


def _goods_and_tax(lines: Sequence[PricedLine]) -> tuple[Decimal, Decimal | None]:
    goods = tax = _ZERO
    tax_known = True
    for line in lines:
        amount = line_total(line.quantity, line.unit_price)
        goods += amount
        if line.tax_rate is None:
            tax_known = False
        else:
            tax += tax_amount(amount, line.tax_rate)
    return goods, tax if tax_known else None


def compare(quotes: Sequence[Quote], today: date) -> Comparison:
    by_quote = {q.quotation_id: {line.key: line for line in q.lines} for q in quotes}
    expired = {q.quotation_id: q.valid_until is not None and q.valid_until < today for q in quotes}
    live = [qid for qid, gone in expired.items() if not gone]
    first_seen: dict[str, PricedLine] = {}
    for q in quotes:
        for line in q.lines:
            first_seen.setdefault(line.key, line)

    rows: list[ItemRow] = []
    all_alike = len(live) > 1
    for key, first in first_seen.items():
        lines = {qid: found.get(key) for qid, found in by_quote.items()}
        in_live = [lines[qid] for qid in live]
        priced = [line for line in in_live if line is not None]
        live_issues = _issues(in_live)
        all_alike = all_alike and not live_issues
        same_basis = not {"unit-differs", "quantity-differs"} & set(live_issues)
        best = min(line.unit_price for line in priced) if len(priced) > 1 and same_basis else None
        cells = {
            qid: Cell(
                line,
                line_total(line.quantity, line.unit_price),
                lowest=qid in live and line.unit_price == best,
            )
            for qid, line in lines.items()
            if line is not None
        }
        rows.append(ItemRow(first.code, first.description, cells, _issues(list(lines.values()))))

    sums = {q.quotation_id: _goods_and_tax(q.lines) for q in quotes}
    landed = {
        q.quotation_id: goods + tax + q.freight
        if (tax := sums[q.quotation_id][1]) is not None and q.freight is not None
        else None
        for q in quotes
        for goods in [sums[q.quotation_id][0]]
    }
    live_totals = [landed[qid] for qid in live]
    known = [t for t in live_totals if t is not None]
    best_total = min(known) if all_alike and len(known) == len(live_totals) else None
    totals = {
        q.quotation_id: Totals(
            goods=sums[q.quotation_id][0],
            tax=sums[q.quotation_id][1],
            total=landed[q.quotation_id],
            unknowns=(("tax",) if sums[q.quotation_id][1] is None else ())
            + (("freight",) if q.freight is None else ()),
            missing_items=len(first_seen) - len(by_quote[q.quotation_id]),
            expired=expired[q.quotation_id],
            lowest=best_total is not None
            and q.quotation_id in live
            and landed[q.quotation_id] == best_total,
        )
        for q in quotes
    }
    return Comparison(rows, totals)
