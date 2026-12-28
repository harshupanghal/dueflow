"""What a Zoho Books record says, in DueFlow's terms: fixed code, no AI, no I/O.

A figure or a date that cannot be read exactly is named or left empty, never guessed.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from app.documents.csv_table import LineFileError
from app.documents.tally import TallyOrder, add_line
from app.procurement.line_file import item_key
from app.rules.quantity import QuantityError, canonical, parse_quantity

NOT_YET_REAL = frozenset({"draft", "void", "pending_approval", "rejected"})


@dataclass(frozen=True)
class Company:
    name: str
    contact_name: str
    email: str
    gst_number: str


def words(row: dict[str, Any], *keys: str) -> str:
    """The first of these fields that says something, on one line."""
    for key in keys:
        value = row.get(key)
        text = " ".join(str(value).split()) if isinstance(value, str | int) else ""
        if text:
            return text
    return ""


def day(row: dict[str, Any], key: str) -> date | None:
    try:
        return date.fromisoformat(words(row, key))
    except ValueError:
        return None


def number(value: Any) -> Decimal | None:
    """JSON has numbers, Zoho sometimes writes them as text; both are read exactly."""
    if isinstance(value, bool) or not isinstance(value, int | str | Decimal):
        return None
    try:
        found = Decimal(value)
    except ArithmeticError:
        return None
    return found if found.is_finite() and abs(found) < 10**12 else None


def _quantity(value: Any) -> str | None:
    found = number(value)
    if found is None:
        return None
    try:
        return canonical(parse_quantity(f"{found.normalize():f}"))
    except QuantityError:
        return None


def item_code(row: dict[str, Any]) -> str:
    """The SKU, or the name of an item without one: the same rule for stock and for orders."""
    return words(row, "sku", "name", "item_name")


def order(row: dict[str, Any]) -> TallyOrder:
    """One sales order with its lines, in the form a Tally export is read into."""
    found = TallyOrder(
        party=words(row, "customer_name"),
        reference=words(row, "reference_number", "salesorder_number"),
        ordered_on=day(row, "date"),
        due_on=day(row, "shipment_date"),
    )
    for line in row.get("line_items") or []:
        code, quantity = item_code(line), _quantity(line.get("quantity"))
        if not code or quantity in (None, "0"):
            found.problems.append(f"{code or 'A line'}: the quantity could not be read.")
        else:
            add_line(found, code, quantity or "", words(line, "unit").casefold())
    if not found.party or not found.reference or found.ordered_on is None:
        found.problems.append("The customer, the order number or the date is missing.")
    if not found.lines and not found.problems:
        found.problems.append("It has no items.")
    return found


def stock_file(items: Iterable[dict[str, Any]]) -> tuple[bytes, int]:
    """A stock count as a CSV file, and how many items had none.

    Zoho gives a figure only for items it counts, so an item without one is not taken as zero."""
    out, left_out, seen = io.StringIO(), 0, set()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("item", "description", "unit", "quantity"))
    for row in items:
        counted = number(row.get("stock_on_hand"))
        if counted is None:
            left_out += 1
            continue
        code, name = item_code(row), words(row, "name")
        if counted < 0:
            raise LineFileError(f"{name}: Zoho Books shows less than zero in stock.")
        quantity = _quantity(row.get("stock_on_hand"))
        if quantity is None or not 1 <= len(code) <= 60:
            raise LineFileError(f"{name[:80]}: the item code or its quantity cannot be used.")
        if item_key(code) in seen:
            raise LineFileError(f"Two items in Zoho Books have the code {code}.")
        seen.add(item_key(code))
        writer.writerow((code, name, words(row, "unit"), quantity))
    if not seen:
        raise LineFileError(
            "Zoho Books gives no stock on hand for any item. Stock tracking has to be on there."
        )
    return out.getvalue().encode(), left_out


def company(row: dict[str, Any]) -> Company:
    """A customer or supplier with the one person Zoho calls its main contact."""
    people = [p for p in row.get("contact_persons") or [] if isinstance(p, dict)]
    main = next((p for p in people if p.get("is_primary_contact") is True), None)
    person = main or row
    full = " ".join(w for w in (words(person, "first_name"), words(person, "last_name")) if w)
    name = words(row, "company_name", "contact_name")
    return Company(name, full or name, words(person, "email"), words(row, "gst_no"))
