"""Which customer orders need attention, and why: pure date rules (no AI, no I/O).

Every reason is a fact that is already true today, with the date or quantity behind it. There is no
risk score and no prediction. What nobody recorded is reported as unknown, not as a problem and not
as fine. Once an order has been dispatched in full, what was late before it no longer matters.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.fulfilment.materials import Readiness

MILESTONES = ("material-ready", "production-done", "inspection-done")


@dataclass(frozen=True)
class Milestone:
    kind: str  # one of MILESTONES
    due_on: date | None
    done_on: date | None


@dataclass(frozen=True)
class Supply:
    """A purchase order this customer order waits for."""

    reference: str
    expected_on: date | None
    complete: bool = False


@dataclass(frozen=True)
class CapacityGap:
    """Hours a work centre lacks for all the work promised by this order's date."""

    centre: str
    hours: Decimal


@dataclass(frozen=True)
class OrderFacts:
    due_on: date | None
    dispatched_in_full: bool
    delivered_in_full: bool
    has_assignee: bool
    milestones: Sequence[Milestone] = ()
    materials: Sequence[Readiness] = ()
    materials_as_of: date | None = None  # the day the material list was counted
    supplies: Sequence[Supply] = ()
    capacity: Sequence[CapacityGap] = ()


@dataclass(frozen=True)
class Reason:
    kind: str
    subject: str | None = None  # a milestone, item key, purchase order number or work centre
    days: int | None = None
    quantity: Decimal | None = None


@dataclass(frozen=True)
class Attention:
    state: str  # delivered | attention | unknown | clear
    reasons: list[Reason]
    unknowns: list[str]  # due-date | assignee | supply-date | shared-stock


def _milestone_reasons(facts: OrderFacts, today: date) -> list[Reason]:
    found = []
    for step in facts.milestones:
        if step.done_on is not None or step.due_on is None:
            continue
        if step.due_on < today:
            found.append(Reason("milestone-overdue", step.kind, (today - step.due_on).days))
        elif facts.due_on is not None and step.due_on > facts.due_on:
            found.append(
                Reason("milestone-after-due", step.kind, (step.due_on - facts.due_on).days)
            )
    return found


def _supply_reasons(facts: OrderFacts, today: date) -> list[Reason]:
    if material_done_on(facts.milestones):
        return []
    planned = [m.due_on for m in facts.milestones if m.kind == "material-ready" and m.due_on]
    needed_by = planned[0] if planned else facts.due_on
    found = []
    for supply in facts.supplies:
        if supply.complete or supply.expected_on is None:
            continue
        if supply.expected_on < today:
            days = (today - supply.expected_on).days
            found.append(Reason("supply-overdue", supply.reference, days))
        elif needed_by is not None and supply.expected_on > needed_by:
            days = (supply.expected_on - needed_by).days
            found.append(Reason("supply-late", supply.reference, days))
    return found


def material_done_on(steps: Iterable[Milestone]) -> date | None:
    """The last day a person recorded that the material was ready, or already used in production."""
    done = [
        m.done_on for m in steps if m.kind in ("material-ready", "production-done") and m.done_on
    ]
    return max(done, default=None)


def list_settled_on(steps: Iterable[Milestone], as_of: date | None) -> date | None:
    """That day, when it is no older than the material list: later news than the list itself."""
    done = material_done_on(steps)
    return done if done and as_of and as_of <= done else None


def _short_reasons(facts: OrderFacts) -> list[Reason]:
    if list_settled_on(facts.milestones, facts.materials_as_of):
        return []
    return [
        Reason("material-short", m.key, quantity=m.short)
        for m in facts.materials
        if m.status == "short"
    ]


def _open_reasons(facts: OrderFacts, today: date) -> list[Reason]:
    """Reasons that only matter while something is still to be dispatched."""
    late, crowded = [], []
    if facts.due_on is not None and facts.due_on < today:
        late = [Reason("dispatch-overdue", None, (today - facts.due_on).days)]
    else:  # once the promised day has passed, hours that lacked before it say nothing new
        crowded = [
            Reason("capacity-short", gap.centre, quantity=gap.hours) for gap in facts.capacity
        ]
    return (
        late
        + _milestone_reasons(facts, today)
        + _short_reasons(facts)
        + _supply_reasons(facts, today)
        + crowded
    )


def _open_unknowns(facts: OrderFacts) -> list[str]:
    found = []
    if not material_done_on(facts.milestones) and any(
        not s.complete and s.expected_on is None for s in facts.supplies
    ):
        found.append("supply-date")
    if not list_settled_on(facts.milestones, facts.materials_as_of) and any(
        m.shared for m in facts.materials
    ):
        found.append("shared-stock")
    return found


def attention_of(facts: OrderFacts, today: date) -> Attention:
    if facts.delivered_in_full:
        return Attention("delivered", [], [])
    unknowns = [] if facts.due_on is not None else ["due-date"]
    if not facts.has_assignee:
        unknowns.append("assignee")
    if facts.dispatched_in_full:
        overdue = facts.due_on is not None and facts.due_on < today
        days = (today - facts.due_on).days if facts.due_on else None
        reasons = [Reason("delivery-unconfirmed", None, days)] if overdue else []
    else:
        reasons = _open_reasons(facts, today)
        unknowns += _open_unknowns(facts)
    state = "attention" if reasons else "unknown" if "due-date" in unknowns else "clear"
    return Attention(state, reasons, unknowns)


_STATE_ORDER = ("attention", "unknown", "clear", "delivered")


_PAST_PROMISE = ("dispatch-overdue", "delivery-unconfirmed")


def reading_order(attention: Attention) -> tuple[int, int, int]:
    """Sorts a list: what needs attention first, the longest past its promise before the rest."""
    late = [r.days or 0 for r in attention.reasons if r.kind in _PAST_PROMISE]
    other = [r.days or 0 for r in attention.reasons if r.kind not in _PAST_PROMISE]
    return _STATE_ORDER.index(attention.state), -max(late, default=0), -max(other, default=0)
