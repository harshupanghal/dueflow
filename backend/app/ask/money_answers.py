"""Answers about money: what is owed, received, invoiced, and what an item was bought for."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Any

from app.ask.facts import Facts
from app.ask.understand import Asked
from app.insights.inbox import inbox_view
from app.insights.patterns import MIN_HISTORY
from app.insights.periods import span_of
from app.insights.view import patterns_view
from app.payments.balances import case_balances, linked_receipts
from app.payments.receivables import receivables
from app.procurement.price_history import DatedQuote, price_history
from app.procurement.stored import money, plain
from app.rules.money import grouped, money_text

Found = dict[str, Any]  # sentence, notes, rows, page
_ZERO = Decimal("0.00")


def found(sentence: str, page: str, rows: list[dict[str, Any]] | None = None, *notes: str) -> Found:
    return {
        "sentence": sentence,
        "page": page,
        "rows": rows or [],
        "notes": [n for n in notes if n],
    }


def many(count: int, one: str, several: str | None = None) -> str:
    return f"{count} {one if count == 1 else several or one + 's'}"


def _unknown_totals(items: list[dict[str, Any]]) -> str:
    unknown = sum(i["outstanding"] is None for i in items)
    if not unknown:
        return ""
    return f"{many(unknown, 'case')} without a confirmed invoice total not counted."


def owed(facts: Facts, asked: Asked) -> Found:
    items = receivables(facts.session, facts.ctx, today=facts.today)["items"]
    name = facts.names["buyer"].get(asked.named or "")
    if asked.named:
        mine = {
            b.case.case_id
            for b in case_balances(facts.session, facts.ctx)
            if b.case.buyer_id == asked.named
        }
        items = [i for i in items if i["caseId"] in mine]
    due = [i for i in items if i["outstanding"] and Decimal(i["outstanding"]) > 0]
    notes = [_unknown_totals(items)]
    if asked.over_days is not None:
        undated = sum(i["ageDays"] is None for i in due)
        due = [i for i in due if i["ageDays"] is not None and i["ageDays"] > asked.over_days]
        notes.append("Days are counted from the invoice date; DueFlow knows no due date.")
        if undated:
            notes.append(f"{many(undated, 'case')} without a confirmed invoice date left out.")
    total = sum((Decimal(i["outstanding"]) for i in due), _ZERO)
    older = f" on invoices older than {asked.over_days} days" if asked.over_days is not None else ""
    who = name or "Your customers"
    if not due:
        verb = "owes" if name else "owe"
        return found(
            f"{who} {verb} nothing{older}, as far as is recorded.", "/payments", [], *notes
        )
    sentence = f"{who} {'owes' if name else 'owe'} {grouped(total)}{older}."
    if asked.named or asked.over_days is not None:
        rows = [
            {
                "type": "case", "id": i["caseId"], "label": i["invoiceNumber"] or i["caseNumber"],
                "who": i["buyerName"], "value": i["outstanding"],
                "note": f"{many(i['ageDays'], 'day')} old" if i["ageDays"] is not None else None,
            }
            for i in due
        ]  # fmt: skip
        return found(sentence, "/payments", rows, *notes)
    by_buyer: dict[str, list[Decimal]] = defaultdict(list)
    for i in due:
        by_buyer[i["buyerName"]].append(Decimal(i["outstanding"]))
    ranked = sorted(by_buyer.items(), key=lambda b: (-sum(b[1]), b[0].casefold()))
    rows = [
        {
            "type": "buyer", "id": buyer, "label": buyer, "value": money_text(sum(amounts, _ZERO)),
            "note": many(len(amounts), "invoice"),
        }
        for buyer, amounts in ranked
    ]  # fmt: skip
    return found(f"{sentence} {ranked[0][0]} owes the most.", "/payments", rows, *notes)


def time_to_pay(facts: Facts, asked: Asked) -> Found:
    customers = patterns_view(facts.session, facts.ctx, today=facts.today)["customers"]
    page = "/overview?part=customers"
    chosen = [c for c in customers if asked.named in (None, c["buyerId"])]
    known = [c for c in chosen if c["typicalDaysToPay"] is not None]
    known.sort(key=lambda c: -Decimal(c["typicalDaysToPay"]))
    rows = [
        {
            "type": "buyer", "id": c["buyerId"], "label": c["name"],
            "value": c["typicalDaysToPay"], "unit": "days",
            "note": many(c["paidCount"], "paid invoice"),
        }
        for c in known
    ]  # fmt: skip
    rule = f"The middle one of all fully paid invoices, known from {MIN_HISTORY} on."
    if not known:
        paid = sum(c["paidCount"] for c in chosen)
        who = facts.names["buyer"].get(asked.named or "", "any customer")
        return found(
            f"There is too little history to say for {who}: {many(paid, 'paid invoice')}.",
            page, [], rule,
        )  # fmt: skip
    first = known[0]
    slowest = "" if asked.named else ", the longest of all"
    sentence = f"{first['name']} usually pays after {first['typicalDaysToPay']} days{slowest}."
    return found(sentence, page, rows, rule)


def receipts_open(facts: Facts, _: Asked) -> Found:
    waiting = inbox_view(facts.session, facts.ctx, today=facts.today)["receipts"]
    rows = [
        {
            "type": "statement", "id": r["statementId"], "label": r["fileName"],
            "value": r["amount"], "note": many(r["count"], "receipt"),
        }
        for r in waiting
    ]  # fmt: skip
    count = sum(r["count"] for r in waiting)
    if not count:
        return found(
            "Every bank receipt has an invoice or a decision.", "/payments?part=statements"
        )
    total = sum((Decimal(r["amount"]) for r in waiting), _ZERO)
    sentence = f"{many(count, 'receipt')} without an invoice, {grouped(total)} in all."
    return found(sentence, "/payments?part=statements", rows)


def _span_words(facts: Facts, asked: Asked) -> tuple[Any, str]:
    span = span_of(asked.period or "all", facts.today)
    return span, f"from {span.first} to {span.last}"


def invoiced(facts: Facts, asked: Asked) -> Found:
    span, days = _span_words(facts, asked)
    balances = case_balances(facts.session, facts.ctx)
    mine = [b for b in balances if b.invoice_date and span.holds(b.invoice_date)]
    known = [b for b in mine if b.invoice_total is not None]
    total = sum((b.invoice_total or _ZERO for b in known), _ZERO)
    undated = sum(b.invoice_date is None for b in balances)
    rows = [
        {
            "type": "case", "id": b.case.case_id, "who": b.buyer_name,
            "label": b.case.invoice_number or b.case.case_number,
            "value": money_text(b.invoice_total), "note": f"dated {b.invoice_date}",
        }
        for b in sorted(known, key=lambda b: (-(b.invoice_total or _ZERO), b.case.case_number))
    ]  # fmt: skip
    return found(
        f"You invoiced {grouped(total)} on {many(len(known), 'invoice')} {days}.",
        "/overview?part=months",
        rows,
        "Confirmed invoice totals only.",
        f"{many(len(mine) - len(known), 'invoice')} of that time without a confirmed total."
        if len(mine) > len(known)
        else "",
        f"{many(undated, 'case')} without an invoice date not counted." if undated else "",
    )


def received(facts: Facts, asked: Asked) -> Found:
    span, days = _span_words(facts, asked)
    amounts = [a for day, a in linked_receipts(facts.session, facts.ctx) if span.holds(day)]
    return found(
        f"The bank received {grouped(sum(amounts, _ZERO))} for your invoices {days}.",
        "/overview?part=months",
        [],
        "Only receipts in the statements added so far, and only those linked to a case.",
    )


def price(facts: Facts, asked: Asked) -> Found:
    placed = facts.workspace.placed
    orders = sorted(placed.values(), key=lambda p: (p.order.added_at, p.order.order_id))
    history = price_history(
        [DatedQuote(p.order.order_id, p.order.ordered_on, p.lines) for p in orders]
    )
    name = facts.names["item"][asked.named or ""]
    points = [p for h in history for p in h.points if p.line.key == asked.named]
    rows = [
        {
            "type": "purchase", "id": placed[p.quotation_id].purchase_id,
            "label": placed[p.quotation_id].order.reference,
            "who": placed[p.quotation_id].vendor_name,
            "value": money(p.line.unit_price),
            "note": f"{plain(p.line.quantity)} {p.line.unit or ''}".strip() + f", {p.quoted_on}",
        }
        for p in points
    ]  # fmt: skip
    if not points:
        return found(f"No purchase order for {name} is recorded.", "/procurement")
    last = points[0]
    unit = f" per {last.line.unit}" if last.line.unit else " each (no unit recorded)"
    sentence = (
        f"The last purchase order for {name} was at {money(last.line.unit_price)}{unit}, "
        f"on {last.quoted_on} from {placed[last.quotation_id].vendor_name}."
    )
    return found(sentence, "/procurement", rows, "Prices on purchase orders, before tax.")
