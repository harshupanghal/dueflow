"""Answers about orders, suppliers, cases, records and stock."""

from __future__ import annotations

from typing import Any

from app.ask.facts import Facts
from app.ask.money_answers import Found, found, many
from app.ask.understand import Asked
from app.fulfilment.view import list_orders
from app.insights.inbox import inbox_view
from app.procurement.line_file import item_key
from app.procurement.stored import plain

_LATE = ("dispatch-overdue", "delivery-unconfirmed")


def _about(facts: Facts, asked: Asked) -> str:
    return f" for {facts.names['buyer'][asked.named]}" if asked.named else ""


def _orders(facts: Facts, asked: Asked, kinds: tuple[str, ...] | None) -> tuple[list[Any], int]:
    """Orders with one of the reasons, and how many live ones have no promised date."""
    rows, undated = [], 0
    for o in list_orders(facts.session, facts.ctx, today=facts.today)["items"]:
        if asked.named not in (None, o["buyerId"]):
            continue
        undated += o["dueOn"] is None and o["state"] != "delivered"
        reasons = [r for r in o["reasons"] if kinds is None or r["kind"] in kinds]
        if reasons and o["state"] == "attention":
            rows.append(
                {
                    "type": "order", "id": o["salesOrderId"], "label": o["reference"],
                    "who": o["buyerName"], "reasons": reasons,
                }
            )  # fmt: skip
    return rows, undated


def _undated(count: int) -> str:
    return f"{many(count, 'order')} without a promised date: nobody can say." if count else ""


def orders_late(facts: Facts, asked: Asked) -> Found:
    rows, undated = _orders(facts, asked, _LATE)
    about = _about(facts, asked)
    if not rows:
        return found(
            f"No order{about} is past its promised date.", "/orders", [], _undated(undated)
        )
    text = many(len(rows), "order") + about + (" is" if len(rows) == 1 else " are")
    return found(f"{text} past the promised date.", "/orders", rows, _undated(undated))


def orders_attention(facts: Facts, asked: Asked) -> Found:
    rows, undated = _orders(facts, asked, None)
    about = _about(facts, asked)
    if not rows:
        return found(f"No order{about} needs attention.", "/orders", [], _undated(undated))
    text = many(len(rows), "order") + about + (" needs" if len(rows) == 1 else " need")
    return found(f"{text} attention.", "/orders", rows, _undated(undated))


def material_short(facts: Facts, asked: Asked) -> Found:
    rows, _ = _orders(facts, asked, ("material-short",))
    mine = [o for o in facts.workspace.orders if asked.named in (None, o.order.buyer_id)]
    blind = sum(o.materials is None and o.dispatched.completed_on is None for o in mine)
    note = f"{many(blind, 'order')} without a material list: not known." if blind else ""
    about = _about(facts, asked)
    if not rows:
        return found(f"No order{about} is known to be short of material.", "/orders", [], note)
    text = many(len(rows), "order") + about + (" is" if len(rows) == 1 else " are")
    return found(f"{text} short of material.", "/orders", rows, note)


def order(facts: Facts, asked: Asked) -> Found:
    [o] = [
        o
        for o in list_orders(facts.session, facts.ctx, today=facts.today)["items"]
        if o["salesOrderId"] == asked.named
    ]
    row = {
        "type": "order", "id": o["salesOrderId"], "label": o["reference"],
        "who": o["buyerName"], "reasons": o["reasons"],
    }  # fmt: skip
    due = f"promised for {o['dueOn']}" if o["dueOn"] else "without a promised date"
    sent = f"{o['itemsDispatched']} of {many(o['itemCount'], 'item')} dispatched in full"
    state = {
        "delivered": f"It was delivered in full on {o['deliveredOn']}.",
        "attention": "It needs attention.",
        "unknown": "Something about it is not recorded, so nobody can say if it is on track.",
        "clear": "Nothing recorded stands in its way.",
    }[o["state"]]
    sentence = f"Order {o['reference']} for {o['buyerName']} is {due}, {sent}. {state}"
    return found(sentence, f"/orders/{o['salesOrderId']}", [row])


def suppliers_late(facts: Facts, _: Asked) -> Found:
    late = inbox_view(facts.session, facts.ctx, today=facts.today)["purchases"]
    undated = sum(p.delivery.timing == "no-date" for p in facts.workspace.placed.values())
    note = (
        f"{many(undated, 'supplier order')} without an expected date: not known." if undated else ""
    )
    rows = [
        {
            "type": "purchase", "id": p["purchaseId"], "label": p["reference"],
            "who": p["vendorName"], "value": str(p["daysLate"]), "unit": "days late",
        }
        for p in late
    ]  # fmt: skip
    if not rows:
        return found("No supplier delivery is overdue.", "/procurement", [], note)
    suppliers = len({p["vendorName"] for p in late})
    sentence = (
        f"{many(len(rows), 'supplier delivery', 'supplier deliveries')} overdue, "
        f"from {many(suppliers, 'supplier')}."
    )
    return found(sentence, "/procurement", rows, note)


def _cases(facts: Facts) -> list[dict[str, Any]]:
    return list(inbox_view(facts.session, facts.ctx, today=facts.today)["cases"])


def approvals(facts: Facts, _: Asked) -> Found:
    rows = [
        {"type": "case", "id": c["caseId"], "label": c["caseNumber"], "who": c["buyerName"]}
        for c in _cases(facts)
        if c["waiting"] == "approval"
    ]
    if not rows:
        return found("No message is waiting for approval.", "/approvals")
    text = many(len(rows), "message") + (" is" if len(rows) == 1 else " are")
    return found(f"{text} waiting for approval.", "/approvals", rows)


def cases_open(facts: Facts, asked: Asked) -> Found:
    name = facts.names["buyer"].get(asked.named or "")
    rows = [
        {
            "type": "case", "id": c["caseId"], "label": c["caseNumber"], "who": c["buyerName"],
            "note": ". ".join(c["issues"]),
        }
        for c in _cases(facts)
        if c["issues"] and (name is None or c["buyerName"] == name)
    ]  # fmt: skip
    about = _about(facts, asked)
    note = "Only cases whose checks were run."
    if not rows:
        return found(f"No case{about} has an open difference.", "/cases", [], note)
    text = many(len(rows), "case") + about + (" has" if len(rows) == 1 else " have")
    return found(f"{text} an open difference.", "/cases", rows, note)


def records_due(facts: Facts, _: Asked) -> Found:
    held = inbox_view(facts.session, facts.ctx, today=facts.today)["records"]
    rows = [
        {
            "type": "record", "id": r["requiredId"], "label": r["name"], "who": r["vendorName"],
            "standing": {"status": r["status"], "on": r["on"], "days": r["days"]},
        }
        for r in held
    ]  # fmt: skip
    note = "Only records on your list."
    if not rows:
        return found("Every record on your list is valid.", "/records", [], note)
    text = many(len(rows), "record") + (" is" if len(rows) == 1 else " are")
    return found(f"{text} missing, expired, about to end or not clear.", "/records", rows, note)


def stock(facts: Facts, asked: Asked) -> Found:
    counted = facts.workspace.stock
    name = facts.names["item"][asked.named or ""]
    if counted is None:
        return found("No stock count has been added yet.", "/stock")
    day = counted.source.as_of
    totals = [
        (unit, quantity)
        for (key, unit), quantity in counted.quantities.items()
        if key == asked.named
    ]
    if not totals:
        return found(f"The stock count of {day} does not name {name}.", "/stock")
    shown = " and ".join(f"{plain(q)} {unit or '(no unit)'}" for unit, q in totals)
    rows = [
        {
            "type": "stock", "id": str(r.file_row), "label": r.code, "who": r.location,
            "value": plain(r.quantity), "unit": r.unit or "no unit", "note": r.description,
        }
        for r in counted.rows
        if item_key(r.code) == asked.named
    ]  # fmt: skip
    note = "As counted that day; what moved since is not in it."
    return found(f"{shown} of {name} in the stock count of {day}.", "/stock", rows, note)
