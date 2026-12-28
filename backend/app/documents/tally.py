"""What DueFlow reads from an XML file exported by Tally: fixed code, no AI, no I/O.

Two exports are known: the stock summary, item by item, and vouchers, of which only sales orders are
read. Tally writes figures as text with the unit behind them (``1,250.500 kg``); a figure written in
any other way is refused or named, never guessed. DueFlow does not connect to Tally.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from xml.etree import ElementTree

from app.documents.csv_table import LineFileError
from app.rules.quantity import Quantity, QuantityError, canonical, parse_quantity

NOT_READABLE = "This Tally file could not be read. Export it again as XML (Data Interchange)."
_DECLARED = re.compile(r"<\?xml[^>]*\?>", re.IGNORECASE)
_START = re.compile(r"<ENVELOPE\b", re.IGNORECASE)
_CONTROL = re.compile(
    r"&#(?:x[0-9a-f]{1,6}|[0-9]{1,7});|[\x00-\x08\x0b\x0c\x0e-\x1f]", re.IGNORECASE
)
_PREFIX = re.compile(r"(</?)[A-Za-z][\w.-]*:")  # Tally's own fields: a prefix it never declares
_QUANTITY = re.compile(
    r"(-|\(-\))?\s*(\d{1,3}(?:,\d{2})*,\d{3}|\d+)(\.\d+)?(?:\s+([^\d\s=][^\d=]*?))?\s*(?:=.*)?"
)
_DAYS = ("%Y%m%d", "%d-%b-%Y", "%d-%b-%y")


@dataclass
class TallyLine:
    item: str
    unit: str
    quantity: str  # plain digits


@dataclass
class TallyOrder:
    party: str
    reference: str
    ordered_on: date | None
    due_on: date | None = None
    lines: list[TallyLine] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # why a person has to add it by hand


def _text(data: bytes) -> str | None:
    """Tally writes UTF-16 or UTF-8, depending on the version and the export settings."""
    try:
        return data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except UnicodeDecodeError:
        return None


def _envelope(data: bytes) -> str | None:
    """The file from its root on, or None when it is not Tally's.

    Written without one pattern for all of it: that took hours on a large file of only spaces."""
    text = (_text(data) or "").lstrip()
    if declared := _DECLARED.match(text):
        text = text[declared.end() :].lstrip()
    return text if _START.match(text) else None


def is_tally(data: bytes) -> bool:
    return _envelope(data) is not None


def _printable(match: re.Match[str]) -> str:
    """Tally writes some control characters as ``&#4;``, which no XML reader accepts."""
    found = match[0]
    if not found.startswith("&#"):
        return ""
    digits = found[2:-1]
    code = int(digits[1:], 16) if digits[0] in "xX" else int(digits)
    return found if code >= 32 or code in (9, 10, 13) else ""


def _root(data: bytes) -> ElementTree.Element:
    text = _envelope(data)
    if text is None:
        raise LineFileError(NOT_READABLE)
    text = _PREFIX.sub(r"\1", _CONTROL.sub(_printable, text))
    try:
        return ElementTree.fromstring(text)  # noqa: S314 - it starts at the root, so no entity can be defined
    except (ElementTree.ParseError, ValueError):
        raise LineFileError(NOT_READABLE) from None


def _value(element: ElementTree.Element, *names: str) -> str:
    """The first of these fields that is filled in."""
    for name in names:
        text = " ".join((element.findtext(name) or "").split())
        if text:
            return text
    return ""


def _quantity(text: str) -> tuple[str, str] | None:
    """The first unit of ``10 Nos = 1 Box`` is the item's own; ``5 Box 3 Nos`` is not one figure."""
    match = _QUANTITY.fullmatch(text)
    if match is None:
        return None
    sign, whole, rest, unit = match.groups()
    try:
        plain = canonical(parse_quantity(whole.replace(",", "") + (rest or "")))
    except QuantityError:
        return None
    return ("-" if sign and plain != "0" else "") + plain, (unit or "").strip().casefold()


def _closing(root: ElementTree.Element) -> Iterator[tuple[str, str]]:
    """Item and closing quantity: from the Stock Summary, or from Tally's own list of items."""
    name = ""
    for element in root.iter():
        if element.tag == "DSPACCNAME":
            name = _value(element, "DSPDISPNAME")
        elif element.tag == "DSPCLQTY":
            yield name, " ".join((element.text or "").split())
        elif element.tag == "STOCKITEM":
            item = " ".join(element.get("NAME", "").split())
            yield item or _value(element, "NAME"), _value(element, "CLOSINGBALANCE")


def stock_rows(data: bytes) -> list[list[str]]:
    """A title row and one row per item with a closing quantity.

    An item without one is left out: the export does not say whether that is none or not counted.
    """
    rows = [["item", "quantity", "unit"]]
    for name, text in _closing(_root(data)):
        if text:
            read = _quantity(text)
            if read is None:
                raise LineFileError(
                    f"{name}: the closing quantity “{text[:40]}” could not be read."
                )
            if read[0].startswith("-"):
                raise LineFileError(
                    f"{name}: Tally shows less than zero in stock. Correct it there and export again."
                )
            rows.append([name, *read])
    if len(rows) == 1:
        raise LineFileError(
            "No items with a closing quantity were found. Export the Stock Summary item by item, "
            "with quantities shown."
        )
    return rows


def _day(text: str) -> date | None:
    for style in _DAYS:
        try:
            return datetime.strptime(text, style).date()  # noqa: DTZ007 - a day, not a moment
        except ValueError:
            continue
    return None


def _entries(voucher: ElementTree.Element) -> Iterator[ElementTree.Element]:
    yield from voucher.iterfind("ALLINVENTORYENTRIES.LIST")
    yield from voucher.iterfind("INVENTORYENTRIES.LIST")


def add_line(order: TallyOrder, item: str, quantity: str, unit: str) -> None:
    """An item split over several lines is one line with their sum, when the unit is the same."""
    same = next((x for x in order.lines if x.item.casefold() == item.casefold()), None)
    if same is None:
        order.lines.append(TallyLine(item, unit, quantity))
    elif same.unit != unit:
        order.problems.append(f"{item} is ordered in two units.")
    else:
        same.quantity = canonical(Quantity(Decimal(same.quantity) + Decimal(quantity)))


def _order(voucher: ElementTree.Element) -> TallyOrder:
    order = TallyOrder(
        party=_value(voucher, "PARTYNAME", "PARTYLEDGERNAME"),
        reference=_value(voucher, "REFERENCE", "VOUCHERNUMBER"),
        ordered_on=_day(_value(voucher, "DATE")),
    )
    due: set[date | None] = set()
    for entry in _entries(voucher):
        item = _value(entry, "STOCKITEMNAME")
        text = _value(entry, "ACTUALQTY", "BILLEDQTY")
        read = _quantity(text)
        if not item or read is None or read[0].startswith("-") or read[0] == "0":
            order.problems.append(f"{item or 'A line'}: the quantity could not be read.")
            continue
        add_line(order, item, *read)
        due |= {_day(" ".join((x.text or "").split())) for x in entry.iter("ORDERDUEDATE")}
    if len(due) == 1:  # lines due on different days leave the order without one date
        [order.due_on] = due
    if not order.party or not order.reference or order.ordered_on is None:
        order.problems.append("The party, the order number or the date is missing.")
    if not order.lines and not order.problems:
        order.problems.append("It has no items.")
    return order


def sales_orders(data: bytes) -> list[TallyOrder]:
    """Every sales order in the file that is neither cancelled nor optional, in its order."""
    found = [
        _order(voucher)
        for voucher in _root(data).iter("VOUCHER")
        if "sales order"
        in (_value(voucher, "VOUCHERTYPENAME") or voucher.get("VCHTYPE", "")).casefold()
        and "Yes" not in (_value(voucher, "ISCANCELLED"), _value(voucher, "ISOPTIONAL"))
    ]
    if not found:
        raise LineFileError(
            "No sales orders were found. Export the sales orders from Tally as XML (Data "
            "Interchange), with all their details."
        )
    return found
