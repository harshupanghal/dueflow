"""Which orders need attention and why (pure rules, 100% coverage floor)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from decimal import Decimal

from app.fulfilment.attention import (
    CapacityGap,
    Milestone,
    OrderFacts,
    Reason,
    Supply,
    attention_of,
    reading_order,
)
from app.fulfilment.materials import Readiness

D = Decimal
TODAY = date(2026, 3, 10)
OPEN = OrderFacts(
    due_on=date(2026, 3, 20), dispatched_in_full=False, delivered_in_full=False, has_assignee=True
)


def day(n: int) -> date:
    return date(2026, 3, n)


def look(**changes: object):
    found = attention_of(replace(OPEN, **changes), TODAY)  # type: ignore[arg-type]
    return found.state, found.reasons, found.unknowns


def test_nothing_late_and_nothing_missing_is_clear() -> None:
    assert look() == ("clear", [], [])


def test_the_due_day_itself_is_not_late() -> None:
    assert look(due_on=TODAY) == ("clear", [], [])
    assert look(due_on=day(9)) == ("attention", [Reason("dispatch-overdue", None, 1)], [])


def test_no_due_date_is_unknown_not_clear_and_a_missing_assignee_is_said() -> None:
    assert look(due_on=None, has_assignee=False) == ("unknown", [], ["due-date", "assignee"])
    assert look(has_assignee=False) == ("clear", [], ["assignee"])


def test_dispatched_in_full_leaves_only_the_missing_proof_of_delivery() -> None:
    late_step = [Milestone("production-done", day(1), None)]
    done = {"dispatched_in_full": True, "milestones": late_step}
    assert look(**done) == ("clear", [], [])
    assert look(**done, due_on=day(8)) == (
        "attention",
        [Reason("delivery-unconfirmed", None, 2)],
        [],
    )
    assert look(**done, due_on=None) == ("unknown", [], ["due-date"])


def test_a_delivered_order_needs_nothing() -> None:
    assert look(delivered_in_full=True, due_on=None, has_assignee=False) == ("delivered", [], [])


def test_steps_overdue_or_planned_after_the_promise() -> None:
    state, reasons, _ = look(
        milestones=[
            Milestone("material-ready", day(5), day(9)),  # done, though late: no longer a reason
            Milestone("production-done", day(9), None),
            Milestone("inspection-done", day(22), None),
        ]
    )
    assert state == "attention"
    assert reasons == [
        Reason("milestone-overdue", "production-done", 1),
        Reason("milestone-after-due", "inspection-done", 2),
    ]
    assert look(milestones=[Milestone("inspection-done", None, None)])[1] == []
    later = [Milestone("inspection-done", day(25), None)]
    assert look(due_on=None, milestones=later) == ("unknown", [], ["due-date"])
    assert look(milestones=[Milestone("inspection-done", TODAY, None)])[1] == []


def test_short_material_is_a_reason_and_coming_material_is_not() -> None:
    materials = [
        Readiness("rod", D(0), D(0), D("2.5"), "short"),
        Readiness("bolt", D(0), D(4), D(0), "coming"),
    ]
    assert look(materials=materials)[1] == [Reason("material-short", "rod", quantity=D("2.5"))]


def test_a_purchase_order_it_waits_for() -> None:
    supplies = [
        Supply("PO-1", day(7)),
        Supply("PO-2", day(21)),  # after the promised date
        Supply("PO-3", day(20)),
        Supply("PO-4", day(1), complete=True),  # everything arrived
        Supply("PO-5", None),
    ]
    state, reasons, unknowns = look(supplies=supplies)
    assert (state, unknowns) == ("attention", ["supply-date"])
    assert reasons == [Reason("supply-overdue", "PO-1", 3), Reason("supply-late", "PO-2", 1)]


def test_material_is_needed_by_its_own_planned_date_when_there_is_one() -> None:
    supplies = [Supply("PO-3", day(18))]
    step = [Milestone("material-ready", day(15), None)]
    assert look(supplies=supplies)[1] == []
    assert look(supplies=supplies, milestones=step)[1] == [Reason("supply-late", "PO-3", 3)]
    assert look(supplies=supplies, due_on=None) == ("unknown", [], ["due-date"])


def test_material_recorded_as_ready_answers_an_older_list_and_late_suppliers() -> None:
    ready = [Milestone("material-ready", day(5), day(6))]
    short = [Readiness("rod", D(0), D(0), D(1), "short")]
    waiting = [Supply("PO-1", day(1)), Supply("PO-2", None)]
    found = look(milestones=ready, materials=short, materials_as_of=day(6), supplies=waiting)
    assert found == ("clear", [], [])
    # A list counted after that day is newer evidence, so its shortage is shown.
    newer = look(milestones=ready, materials=short, materials_as_of=day(7), supplies=waiting)
    assert newer == ("attention", [Reason("material-short", "rod", quantity=D(1))], [])


def test_finished_production_answers_the_material_questions_too() -> None:
    done = [Milestone("material-ready", None, day(3)), Milestone("production-done", None, day(6))]
    short = [Readiness("rod", D(0), D(0), D(1), "short", shared=True)]
    waiting = [Supply("PO-1", day(1))]
    found = look(milestones=done, materials=short, materials_as_of=day(5), supplies=waiting)
    assert found == ("clear", [], [])


def test_stock_that_two_orders_may_both_be_counting_is_said_to_be_unknown() -> None:
    shared = [Readiness("rod", D(0), D(0), D(0), "ready", shared=True)]
    assert look(materials=shared) == ("clear", [], ["shared-stock"])
    assert look(materials=shared, dispatched_in_full=True) == ("clear", [], [])


def test_too_few_hours_by_the_promised_date_are_a_reason_until_that_date_has_passed() -> None:
    gaps = [CapacityGap("CNC", D("7.5"))]
    assert look(capacity=gaps)[1] == [Reason("capacity-short", "CNC", quantity=D("7.5"))]
    assert look(capacity=gaps, due_on=TODAY)[1] == [
        Reason("capacity-short", "CNC", quantity=D("7.5"))
    ]
    assert look(capacity=gaps, due_on=day(9))[1] == [Reason("dispatch-overdue", None, 1)]
    assert look(capacity=gaps, dispatched_in_full=True)[1] == []


def test_the_list_starts_with_what_has_been_late_longest() -> None:
    late = attention_of(replace(OPEN, due_on=day(1)), TODAY)
    later = attention_of(replace(OPEN, due_on=day(9)), TODAY)
    short = attention_of(
        replace(OPEN, materials=[Readiness("rod", D(0), D(0), D(1), "short")]), TODAY
    )
    supplier = attention_of(replace(OPEN, supplies=[Supply("PO-1", date(2026, 1, 1))]), TODAY)
    unknown = attention_of(replace(OPEN, due_on=None), TODAY)
    clear = attention_of(OPEN, TODAY)
    done = attention_of(replace(OPEN, delivered_in_full=True), TODAY)
    shuffled = [done, clear, short, unknown, supplier, later, late]
    assert sorted(shuffled, key=reading_order) == [
        late,
        later,
        supplier,  # its supplier is later still, but the order itself is not late yet
        short,
        unknown,
        clear,
        done,
    ]
