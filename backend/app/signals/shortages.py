"""Every item open orders need, and every work centre they load, across the workspace.

Built from the same shared figures the order pages show, so the two never disagree.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from app.fulfilment.attention import list_settled_on
from app.fulfilment.materials import Readiness, Spot
from app.fulfilment.records import OrderRecord, Workspace, supply_lines, work_left
from app.inventory.capacity import Load
from app.platform.models import MaterialLine
from app.procurement.line_file import item_key
from app.procurement.stored import plain

_NONE = Decimal(0)
Claim = tuple[OrderRecord, MaterialLine, Readiness]


def order_ref(r: OrderRecord) -> dict[str, Any]:
    return {
        "salesOrderId": r.id,
        "reference": r.order.reference,
        "buyerName": r.buyer_name,
        "dueOn": r.order.due_on.isoformat() if r.order.due_on else None,
    }


def _sent(r: OrderRecord) -> bool:
    return r.dispatched.completed_on is not None


def _settled(r: OrderRecord) -> bool:
    as_of = r.material_list.as_of if r.material_list else None
    return _sent(r) or list_settled_on(r.milestones.values(), as_of) is not None


def _by_promise(r: OrderRecord) -> tuple[date, date]:
    return r.order.due_on or date.max, r.order.ordered_on


def _owed(ws: Workspace, spot: Spot) -> list[dict[str, Any]]:
    """Purchase orders that still owe the item and that no customer order is linked to."""
    linked = {supply_id for r in ws.orders for supply_id in r.supply_ids}
    found = []
    for order_id, placed in ws.placed.items():
        line = supply_lines(placed).get(spot[0])
        if order_id in linked or line is None or line.unit != spot[1]:
            continue
        owed = line.ordered - sum((q for _, q in line.received), _NONE)
        if owed > 0:
            found.append(
                {
                    "purchaseId": placed.purchase_id,
                    "reference": placed.order.reference,
                    "vendorName": placed.vendor_name,
                    "quantity": plain(owed),
                }
            )
    return found


def _total(values: list[Decimal]) -> str | None:
    return plain(sum(values, _NONE))


def _item(ws: Workspace, spot: Spot, claims: list[Claim]) -> dict[str, Any]:
    waiting = [c for c in claims if not _settled(c[0])]
    first = waiting[0]
    short = [found.short for _, _, found in waiting]
    return {
        "item": first[1].code,
        "description": next((line.description for _, line, _ in waiting if line.description), None),
        "unit": spot[1],
        "counted": plain(first[2].counted),
        # Kept by orders whose material is already ready; it leaves less for the ones below.
        "setAside": _total([f.available + f.arrived for r, _, f in claims if _settled(r)])
        if first[2].counted is not None
        else None,
        "needed": _total([line.needed for _, line, _ in waiting]),
        "inHand": _total(
            [min(found.available + found.arrived, line.needed) for _, line, found in waiting]
        ),
        "coming": _total([found.coming for _, _, found in waiting]),
        "short": _total(short),
        "shared": any(found.shared for _, _, found in waiting),
        "orders": [
            {
                **order_ref(r),
                "needed": plain(line.needed),
                "coming": plain(found.coming),
                "short": plain(found.short),
                "status": found.status,
            }
            for r, line, found in waiting
        ],
        "notLinked": _owed(ws, spot) if any(short) else [],
    }


def materials_view(ws: Workspace) -> list[dict[str, Any]]:
    """Short items first, then the ones needed soonest."""
    claims: dict[Spot, list[Claim]] = defaultdict(list)
    for r in sorted(ws.orders, key=_by_promise):
        if r.materials:
            for line, found in zip(r.materials.lines, r.materials.readiness, strict=True):
                claims[item_key(line.code), line.unit].append((r, line, found))
    open_items = [
        (spot, found) for spot, found in claims.items() if any(not _settled(c[0]) for c in found)
    ]
    items = [_item(ws, spot, found) for spot, found in open_items]
    return sorted(items, key=lambda i: (i["short"] == "0", i["orders"][0]["dueOn"] or "9999"))


def _load_view(r: OrderRecord, line: Load) -> dict[str, Any]:
    return {
        **order_ref(r),
        "hours": plain(line.hours),
        "promisedHours": plain(line.needed),
        "availableHours": plain(line.available),
        "short": plain(line.short),
    }


def centres_view(ws: Workspace) -> list[dict[str, Any]]:
    by_id = {r.id: r for r in ws.orders}
    undated: dict[str, Decimal] = defaultdict(Decimal)
    for row, match in ws.load.matches:
        r = by_id.get(match.order_id or "")
        if r and ws.work and r.order.due_on is None and work_left(r, ws.work.source.as_of):
            undated[item_key(row.centre)] += row.hours
    found = []
    for key, name in ws.load.names.items():
        hours = ws.load.hours.get(key)
        lines = ws.load.loads.get(key, [])
        found.append(
            {
                "name": name,
                "hoursPerDay": plain(hours.per_day) if hours else None,
                "daysPerWeek": hours.days_per_week if hours else None,
                "undatedHours": plain(undated[key]),
                "orders": [_load_view(by_id[line.order_id], line) for line in lines],
            }
        )
    return sorted(
        found, key=lambda c: all(not o["short"] or o["short"] == "0" for o in c["orders"])
    )


def unknowns_view(ws: Workspace) -> dict[str, Any]:
    """What could not be checked, so that silence is never read as 'fine'."""
    waiting = [r for r in sorted(ws.orders, key=_by_promise) if not _sent(r)]
    named = {match.order_id for _, match in ws.load.matches}
    return {
        "noMaterialList": [order_ref(r) for r in waiting if r.materials is None and not _made(r)],
        "noWork": [order_ref(r) for r in waiting if ws.work and r.id not in named and not _made(r)],
        "unmatchedWork": [
            {
                "fileRow": row.file_row,
                "order": row.order_reference,
                "buyer": row.buyer,
                "centre": row.centre,
                "hours": plain(row.hours),
                "problem": match.problem,
            }
            for row, match in ws.load.matches
            if match.problem
        ],
    }


def _made(r: OrderRecord) -> bool:
    made = r.milestones.get("production-done")
    return made is not None and made.done_on is not None
