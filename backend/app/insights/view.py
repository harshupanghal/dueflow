"""Cash, customers, margin signals and repeats, each figure with the records behind it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.insights.history import (
    History,
    invoice_facts,
    last_prices,
    load_history,
    order_figures,
    pattern_events,
)
from app.insights.margin import order_margins
from app.insights.patterns import MIN_HISTORY, Customer, Event, Pattern, customers, repeats
from app.insights.periods import Span, span_of
from app.payments.receivables import receivables
from app.platform.context import WorkspaceContext
from app.procurement.stored import money, plain
from app.procurement.supply import PlacedOrder
from app.rules.money import line_total, money_text


def _customer(customer: Customer, numbers: dict[str, tuple[str, str | None]]) -> dict[str, Any]:
    return {
        "buyerId": customer.buyer_id,
        "name": customer.name,
        "invoiced": money_text(customer.invoiced),
        "invoicedShare": plain(customer.invoiced_share),
        "outstanding": money_text(customer.outstanding),
        "outstandingShare": plain(customer.outstanding_share),
        "unknownTotals": customer.unknown_totals,
        "paidCount": customer.paid_count,
        "typicalDaysToPay": plain(customer.typical_days),
        "checked": customer.checked,
        "withExceptions": customer.with_exceptions,
        "invoices": [
            {
                "caseId": i.case_id,
                "caseNumber": numbers[i.case_id][0],
                "invoiceNumber": numbers[i.case_id][1],
                "total": money_text(i.total),
                "outstanding": money_text(i.outstanding),
                "daysToPay": i.days_to_pay,
                "exceptions": i.open_or_past_exceptions,
            }
            for i in customer.invoices
        ],
    }


def _price_moves(history: History, span: Span) -> list[dict[str, Any]]:
    """Items whose last purchase order of the period changed the price, largest rise first."""
    placed = history.workspace.placed
    rows: list[dict[str, Any]] = []
    for item in history.prices:
        recent = [n for n, p in enumerate(item.points) if span.holds(p.quoted_on)]
        if not recent or not (last := item.points[recent[0]]).change:
            continue
        before = next(p for p in item.points[recent[0] + 1 :] if p.line.unit == last.line.unit)
        extra = line_total(last.line.quantity, last.line.unit_price) - line_total(
            last.line.quantity, before.line.unit_price
        )
        rows.append(
            {
                "item": item.code,
                "unit": last.line.unit,
                "changePercent": plain(last.change_percent),
                "extraCost": money_text(extra),
                "quantity": plain(last.line.quantity),
                "last": _priced(placed[last.quotation_id], last.line.unit_price),
                "before": _priced(placed[before.quotation_id], before.line.unit_price),
            }
        )
    return sorted(rows, key=lambda r: (-Decimal(r["changePercent"]), r["item"]))


def _priced(placed: PlacedOrder, price: Decimal) -> dict[str, Any]:
    return {
        "purchaseId": placed.purchase_id,
        "reference": placed.order.reference,
        "vendorName": placed.vendor_name,
        "orderedOn": placed.order.ordered_on.isoformat(),
        "unitPrice": money(price),
    }


def _margins(history: History, span: Span) -> dict[str, Any]:
    names = {o.id: (o.order.reference, o.buyer_name) for o in history.workspace.orders}
    found, left_out = order_margins(order_figures(history, span), last_prices(history))

    def order(order_id: str) -> dict[str, Any]:
        reference, buyer_name = names[order_id]
        return {"salesOrderId": order_id, "reference": reference, "buyerName": buyer_name}

    return {
        "orders": [
            {
                **order(m.order_id),
                "invoiced": money_text(m.invoiced),
                "material": money_text(m.material),
                "left": money_text(m.left),
                "materialShare": plain(m.material_share),
            }
            for m in found
        ],
        "leftOut": [
            {"reason": reason, "orders": [order(i) for i in ids]}
            for reason, ids in left_out.items()
            if ids
        ],
    }


def _repeat(pattern: Pattern, history: History) -> dict[str, Any]:
    def record(event: Event) -> dict[str, str]:
        if event.kind == "supplier-late":
            purchase_id = history.workspace.placed[event.record_id].purchase_id
            return {"type": "purchase", "id": purchase_id, "label": event.label}
        kind = "case" if event.kind in ("exception", "missing-document") else "order"
        return {"type": kind, "id": event.record_id, "label": event.label}

    return {
        "kind": pattern.kind,
        "subject": pattern.subject,
        "who": pattern.who,
        "count": len(pattern.happened),
        "outOf": pattern.out_of,
        "records": [record(e) for e in pattern.happened],
    }


def patterns_view(
    session: Session, ctx: WorkspaceContext, *, today: date, period: str = "all"
) -> dict[str, Any]:
    """Of one period; what is owed is always as of today, whatever the period."""
    span = span_of(period, today)
    history = load_history(session, ctx, today)
    numbers = {
        b.case.case_id: (b.case.case_number, b.case.invoice_number) for b in history.balances
    }
    facts = invoice_facts(history)
    events = [e for e in pattern_events(history, today) if span.holds(e.on)]
    return {
        "today": today.isoformat(),
        "period": {
            "name": period,
            "first": span.first.isoformat() if span.first else None,
            "last": span.last.isoformat() if span.last else None,
        },
        # Without a confirmed invoice date nobody can say which period a case belongs to.
        "undated": sum(not span.holds(f.invoice_date) for f in facts if f.invoice_date is None),
        "minHistory": MIN_HISTORY,
        "cash": receivables(session, ctx, today=today)["summary"],
        "customers": [
            _customer(c, numbers)
            for c in customers([f for f in facts if span.holds(f.invoice_date)])
        ],
        "prices": _price_moves(history, span),
        "margins": _margins(history, span),
        "repeats": [_repeat(p, history) for p in repeats(events)],
    }
