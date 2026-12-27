"""Read the recorded history of every module once, as the facts the pattern rules work on."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.compliance.cases import CaseFile, CaseFiles, Period, case_files
from app.exceptions.service import checked_cases
from app.fulfilment.records import OrderRecord, Workspace, load_workspace
from app.insights.margin import Item, OrderFigures
from app.insights.patterns import Event, InvoiceFact
from app.insights.periods import Span
from app.payments.balances import Balance, case_balances
from app.platform.context import WorkspaceContext
from app.platform.models import CaseException
from app.procurement.line_file import item_key
from app.procurement.price_history import DatedQuote, ItemHistory, price_history

_DATED = ("on-time", "late", "overdue")  # deliveries whose date has come


@dataclass(frozen=True)
class History:
    balances: list[Balance]
    cases: CaseFiles
    checked: set[str]
    workspace: Workspace
    prices: list[ItemHistory]  # of purchase orders, whoever the supplier was


def load_history(session: Session, ctx: WorkspaceContext, today: date) -> History:
    workspace = load_workspace(session, ctx, today)
    orders = sorted(workspace.placed.values(), key=lambda p: (p.order.added_at, p.order.order_id))
    return History(
        case_balances(session, ctx),
        case_files(session, ctx, Period()),
        checked_cases(session, ctx),
        workspace,
        price_history([DatedQuote(p.order.order_id, p.order.ordered_on, p.lines) for p in orders]),
    )


def counted_exceptions(file: CaseFile) -> list[CaseException]:
    """Differences that were really there: not a missing input, not one a person called no issue."""
    return [
        e
        for e in file.exceptions
        if e.uncertainty != "cannot-determine" and e.resolution_outcome != "not-an-issue"
    ]


def invoice_facts(history: History) -> list[InvoiceFact]:
    exceptions = {f.case.case_id: len(counted_exceptions(f)) for f in history.cases.files}
    return [
        InvoiceFact(
            case_id=b.case.case_id,
            buyer_id=b.case.buyer_id,
            buyer_name=b.buyer_name,
            total=b.invoice_total,
            outstanding=b.payment.outstanding,
            invoice_date=b.invoice_date,
            paid_on=b.last_received_on if b.payment.status in ("paid", "settled") else None,
            checked=b.case.case_id in history.checked,
            open_or_past_exceptions=exceptions.get(b.case.case_id, 0),
        )
        for b in history.balances
    ]


def _case_events(history: History) -> list[Event]:
    files = [f for f in history.cases.files if f.case.case_id in history.checked]
    found = {f.case.case_id: {e.category for e in counted_exceptions(f)} for f in files}
    categories = sorted({c for mine in found.values() for c in mine})
    events = []
    for file in files:
        case_id, number = file.case.case_id, file.case.case_number
        held = {d.document_type for d in file.documents}
        day = file.invoice_date
        events += [
            Event("exception", c, file.buyer_name, case_id, number, c in found[case_id], day)
            for c in categories
        ]
        events += [
            Event("missing-document", kind, None, case_id, number, kind not in held, day)
            for kind in history.cases.required
        ]
    return events


def _step_events(order: OrderRecord, today: date) -> list[Event]:
    """Planned steps whose day has come. A step left open on a sent order is not known."""
    sent = order.dispatched.completed_on is not None
    events = []
    for step in order.milestones.values():
        done = step.done_on or (None if sent else today)
        if step.due_on is None or done is None or (step.done_on is None and step.due_on >= today):
            continue
        late = done > step.due_on
        events.append(
                Event(
                    "step-late", step.kind, None, order.id, order.order.reference, late, step.due_on
                )
            )  # fmt: skip
    return events


def pattern_events(history: History, today: date) -> list[Event]:
    events = _case_events(history)
    for placed in history.workspace.placed.values():
        if placed.delivery.timing in _DATED:
            events.append(
                Event(
                    "supplier-late", "delivery", placed.vendor_name, placed.order.order_id,
                    placed.order.reference, placed.delivery.timing != "on-time",
                    placed.delivery.expected_on,
                )
            )  # fmt: skip
    for order in history.workspace.orders:
        events += _step_events(order, today)
        if order.dispatched.timing in _DATED:
            late = order.dispatched.timing != "on-time"
            events.append(
                Event(
                    "sent-late", "dispatch", None, order.id, order.order.reference, late,
                    order.dispatched.expected_on,
                )
            )  # fmt: skip
    return events


def last_prices(history: History) -> dict[Item, Decimal]:
    """The price of the last purchase order for each item and unit."""
    prices: dict[Item, Decimal] = {}
    for item in history.prices:
        for point in item.points:  # newest first
            prices.setdefault((point.line.key, point.line.unit), point.line.unit_price)
    return prices


def order_figures(history: History, span: Span) -> list[OrderFigures]:
    """Orders sent in the period; one not sent yet belongs to all time only."""
    invoiced: dict[tuple[str, str], list[Decimal | None]] = defaultdict(list)
    for file in history.cases.files:
        amount = file.amount("invoice.taxableTotal")
        key = (file.case.buyer_id, file.case.po_reference.lower())
        invoiced[key].append(Decimal(amount) if amount else None)
    return [
        OrderFigures(
            o.id,
            sent_in_full=o.dispatched.completed_on is not None,
            needed=[((item_key(m.code), m.unit), m.needed) for m in o.material_lines] or None,
            invoiced=invoiced[o.order.buyer_id, o.order.reference.lower()],
        )
        for o in history.workspace.orders
        if span.holds(o.dispatched.completed_on)
    ]
