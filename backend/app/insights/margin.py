"""What bought material costs against what the customer order was invoiced for (pure money rules).

It covers bought material only, at the price of the last purchase order for each item. Labour,
overhead, freight and waste are not in DueFlow, so what is left over is not called profit. One
unknown price or amount leaves the whole order out, with the reason.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.insights.patterns import share
from app.rules.money import line_total

Item = tuple[str, str | None]  # item key and unit


@dataclass(frozen=True)
class OrderFigures:
    order_id: str
    sent_in_full: bool
    needed: Sequence[tuple[Item, Decimal]] | None  # None: no material list
    # Taxable totals of the invoices that name the order; None for one nobody confirmed.
    invoiced: Sequence[Decimal | None]


@dataclass(frozen=True)
class OrderMargin:
    order_id: str
    invoiced: Decimal
    material: Decimal
    left: Decimal  # negative when the material cost more
    material_share: Decimal | None  # percent of the amount invoiced


# Why an order has no figure, in the order they are checked.
LEFT_OUT = ("not-sent", "no-material-list", "no-price", "no-invoice-value")


def _reason(order: OrderFigures, prices: Mapping[Item, Decimal]) -> str | None:
    if not order.sent_in_full:
        return "not-sent"
    if not order.needed:
        return "no-material-list"
    if any(item not in prices for item, _ in order.needed):
        return "no-price"
    if not order.invoiced or None in order.invoiced:
        return "no-invoice-value"
    return None


def order_margins(
    orders: Sequence[OrderFigures], prices: Mapping[Item, Decimal]
) -> tuple[list[OrderMargin], dict[str, list[str]]]:
    """Orders with a figure, the largest material share first; the others by reason."""
    found: list[OrderMargin] = []
    left_out: dict[str, list[str]] = {reason: [] for reason in LEFT_OUT}
    for order in orders:
        reason = _reason(order, prices)
        if reason:
            left_out[reason].append(order.order_id)
            continue
        invoiced = sum((v for v in order.invoiced if v is not None), Decimal("0.00"))
        costs = [line_total(quantity, prices[item]) for item, quantity in order.needed or ()]
        material = sum(costs, Decimal("0.00"))
        found.append(
            OrderMargin(
                order.order_id, invoiced, material, invoiced - material, share(material, invoiced)
            )
        )
    found.sort(key=lambda m: (-(m.material_share or Decimal(0)), m.order_id))
    return found, left_out
