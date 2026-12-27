"""Priced lines found in the table of a supplier's PDF or scan, for a person to check.

Fixed code, no AI, no I/O. Nothing here is saved: what cannot be read is left blank with the reason,
and every line carries the text it was read from.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal

from app.documents.word_table import (
    Column,
    Line,
    Word,
    cell_text,
    columns_in,
    line_text,
    lines_of,
    stacked,
    under,
)
from app.procurement.line_file import COLUMNS, MAX_ROWS
from app.rules.money import line_total, money_text, parse_amount
from app.rules.quantity import QuantityError, canonical, parse_quantity

TITLES = {
    **COLUMNS,
    "description": (*COLUMNS["description"], "descriptionofgoods", "product", "goods", "details"),
    "amount": ("amount", "total", "value", "taxablevalue", "linetotal", "netamount"),
}
_NUMBER = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,3}(?:,\d{2})*,\d{3}|\d+)(\.\d+)?\s*(?:/-)?\s*%?\s*(?:/?\s*([a-z]+)\.?)?",
    re.IGNORECASE,
)
LONGEST_NUMBER = 60
_TOTAL = re.compile(r"(?:sub|grand|net)?[ -]?total\b", re.IGNORECASE)
_DIGIT = re.compile(r"\d")


@dataclass(frozen=True)
class FoundLine:
    page: int
    text: str
    item: str = ""
    description: str = ""
    unit: str = ""
    quantity: str = ""  # blank when it could not be read
    unit_price: str = ""
    tax_rate: str = ""
    check: str | None = None  # what the person should look at, in words


@dataclass
class Found:
    lines: list[FoundLine] = field(default_factory=list)
    not_read: list[tuple[int, str]] = field(default_factory=list)  # page and text, in the table
    empty_pages: list[int] = field(default_factory=list)  # pages where no line was found


def _number(words: Sequence[Word]) -> tuple[str, str]:
    """A figure in plain digits and the unit written after it; blank when either is in doubt."""
    text = " ".join(cell_text(words).split())  # single spaces: the pattern is slow on many
    match = _NUMBER.fullmatch(text) if len(text) <= LONGEST_NUMBER else None
    if match is None or not all(word.sure for word in words):
        return "", ""
    return match[1].replace(",", "") + (match[2] or ""), (match[3] or "").casefold()


def _quantity(words: Sequence[Word]) -> tuple[str, str]:
    digits, unit = _number(words)
    try:
        text = canonical(parse_quantity(digits))
    except QuantityError:
        return "", ""
    return ("", "") if text == "0" else (text, unit)


def _price(words: Sequence[Word]) -> str:
    digits, _ = _number(words)
    return digits if parse_amount(digits, places=4) else ""


def _tax(words: Sequence[Word]) -> str:
    digits, _ = _number(words)
    rate = parse_amount(digits, allow_zero=True)
    return digits if rate is not None and rate <= 100 else ""


def _check(quantity: str, price: str, amount: Sequence[Word]) -> str | None:
    """Multiplying what was read must give the amount the document prints for the line."""
    blank = [name for name, value in (("quantity", quantity), ("unit price", price)) if not value]
    if blank:
        return f"The {' and the '.join(blank)} could not be read."
    stated = parse_amount(_number(amount)[0]) if amount else None
    total = line_total(Decimal(quantity), Decimal(price))
    if stated is None or stated == total:
        return None
    return (
        f"{quantity} at {price} is {money_text(total)}, but the document says {money_text(stated)}."
    )


def _found(page: int, line: Line, words: dict[str | None, list[Word]]) -> FoundLine | None:
    """The line as an item, or ``None`` when nothing in it looks like a quantity or a price."""
    given = {name: words.get(name, []) for name in TITLES}
    if not any(_DIGIT.search(cell_text(given[name])) for name in ("quantity", "unitPrice")):
        return None
    quantity, unit = _quantity(given["quantity"])
    price = _price(given["unitPrice"])
    return FoundLine(
        page=page,
        text=line_text(line)[:500],
        item=cell_text(given["item"])[:60],
        description=cell_text(given["description"])[:200],
        unit=(cell_text(given["unit"]).casefold().rstrip(".") or unit)[:20],
        quantity=quantity,
        unit_price=price,
        tax_rate=_tax(given["taxRate"]),
        check=_check(quantity, price, given["amount"]),
    )


def _is_title(columns: Sequence[Column]) -> bool:
    names = [c.name for c in columns if c.name]
    return (
        {"quantity", "unitPrice"} <= set(names)
        and bool({"item", "description"} & set(names))
        and len(names) == len(set(names))
    )


def _titles(lines: Sequence[Line], at: int) -> tuple[list[Column], int] | None:
    """The columns when a row of titles, on one or two lines, starts here, and where it ends."""
    columns = columns_in(lines[at], TITLES)
    if _is_title(columns):
        return columns, at + 1
    if at + 1 < len(lines) and not _is_title(columns_in(lines[at + 1], TITLES)):
        columns = columns_in(stacked(lines[at], lines[at + 1]), TITLES)
        if _is_title(columns):
            return columns, at + 2
    return None


def _continues(line: Line, words: dict[str | None, list[Word]], before: Line) -> bool:
    """More of the description of the line just above."""
    gap = line[0][0].top - before[0][0].top
    return set(words) == {"description"} and gap <= 1.8 * line[0][0].height


def _read_page(page: int, lines: Sequence[Line], columns: list[Column], found: Found) -> list[Column]:  # fmt: skip
    """Adds what the page holds; returns its columns, which a next page without titles keeps."""
    at, last, waiting, charged = 0, None, list[tuple[int, str]](), False
    while at < len(lines):
        titles = _titles(lines, at)
        if titles is not None:
            columns, at = titles
            last = None
            continue
        line, at = lines[at], at + 1
        if not columns:
            continue
        words = under(line, columns)
        item = _found(page, line, words)
        ended = any(_TOTAL.match(cell_text(cell)) for cell in line)
        if ended and (item is None or item.check):
            found.not_read += waiting
            columns, last, waiting, charged = [], None, [], False
        elif item is not None:
            found.not_read += waiting
            waiting, charged = [], False
            found.lines.append(item)
            last = line
        elif last is not None and _continues(line, words, last):
            more = line_text(line)
            above = found.lines[-1]
            found.lines[-1] = replace(
                above,
                text=f"{above.text} / {more}"[:500],
                description=f"{above.description} {more}".strip()[:200],
            )
            last = line
        else:
            waiting.append((page, line_text(line)[:500]))
            charged |= bool(_DIGIT.search(cell_text(words.get("amount", []))))
    if charged:  # the table ran to the end of the page and an amount in it was not read
        found.not_read += waiting
    return columns


def find_lines(pages: Sequence[Sequence[Word]]) -> Found:
    """Every line of the tables, page by page, up to the most a quotation may have."""
    found, columns = Found(), list[Column]()
    for number, words in enumerate(pages, start=1):
        before = len(found.lines)
        columns = _read_page(number, lines_of(words), columns, found)
        if len(found.lines) == before:
            found.empty_pages.append(number)
    found.not_read += [(line.page, line.text) for line in found.lines[MAX_ROWS:]]
    del found.lines[MAX_ROWS:]
    return found
