"""Which question was asked: every word accounted for, or no answer (pure)."""

from __future__ import annotations

import pytest

from app.ask.kinds import KINDS
from app.ask.understand import Asked, NotUnderstood, understand

NAMES = {
    "buyer": {
        "b1": "Zenith Motors Pvt Ltd",
        "b2": "Zenith Tools",
        "b3": "Orbit Gears",
        "b4": "Stock Traders",
    },
    "item": {"rod": "ROD", "gear 1": "GEAR-1", "gear": "GEAR"},
    "order": {"o1": "SO-1", "o2": "SO-11"},
}


def _asked(question: str) -> tuple[str, str | None, str | None, int | None]:
    found = understand(question, NAMES)
    assert isinstance(found, Asked), (question, found)
    return found.kind.name, found.named, found.period, found.over_days


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Who owes us the most?", ("owed", None, None, None)),
        ("how much does orbit owe us", ("owed-by", "b3", None, None)),
        ("How much does Zenith Motors owe?", ("owed-by", "b1", None, None)),
        ("how much do STOCK TRADERS owe", ("owed-by", "b4", None, None)),
        ("invoices unpaid over 90 days", ("owed", None, None, 90)),
        ("what does Orbit owe that is older than 30 days", ("owed-by", "b3", None, 30)),
        ("Which customers are slow to pay?", ("time-to-pay", None, None, None)),
        ("late orders for Orbit", ("orders-late", "b3", None, None)),
        ("orders short of stock", ("material-short", None, None, None)),  # not Stock Traders
        ("Which suppliers are late?", ("suppliers-late", None, None, None)),
        ("is SO-1 late?", ("order", "o1", None, None)),
        ("where is order SO-11", ("order", "o2", None, None)),
        ("how much rod do we have", ("stock", "rod", None, None)),
        ("price of gear-1", ("price", "gear 1", None, None)),
        ("which payments have no invoice", ("receipts-open", None, None, None)),
        ("what was invoiced last three months", ("invoiced", None, "last-3-months", None)),
        (
            "how much money did we receive this financial year",
            ("received", None, "this-year", None),
        ),
    ],
)
def test_a_question_is_recognised_in_several_wordings(question: str, expected: tuple) -> None:
    assert _asked(question) == expected


def test_every_example_is_understood_as_its_own_question() -> None:
    for kind in KINDS:
        text = kind.example.format(buyer="Orbit Gears", item="ROD", order="SO-1")
        assert _asked(text)[0] == kind.name


@pytest.mark.parametrize(
    ("question", "words"),
    [
        ("which orders are not late", ["not"]),  # never answered as if "not" were not there
        ("How much does Zenith Motors at Zenith owe", ["Zenith"]),
        ("late orders and invoices", ["and", "invoices"]),
        ("invoices unpaid under 90 days", ["under", "90", "days"]),
        ("invoices unpaid over 90 kg", ["over", "90", "kg"]),
        ("How much did we invoice Orbit last month", ["Orbit"]),
        ("which orders are late this month", ["month"]),
        ("What is the weather in Pune?", ["weather", "Pune"]),
        ("what do we owe Orbit", []),  # money the other way round is not kept
        ("how much did we invoice", []),  # no period
        ("what is overdue", []),
        ("?!", []),
    ],
)
def test_one_unexpected_word_means_no_answer(question: str, words: list[str]) -> None:
    found = understand(question, NAMES)
    assert isinstance(found, NotUnderstood), found
    assert (found.words, found.which) == (words, [])


def test_several_fitting_names_or_questions_are_named_instead_of_chosen() -> None:
    names = understand("How much does Zenith owe?", NAMES)
    assert isinstance(names, NotUnderstood)
    assert names.which == ["Zenith Motors Pvt Ltd", "Zenith Tools"]
    kinds = understand("which deliveries are late", NAMES)
    assert isinstance(kinds, NotUnderstood)
    assert [k.name for k in kinds.kinds] == ["orders-late", "suppliers-late"]


def test_a_workspace_without_names_can_still_ask() -> None:
    found = understand("who owes us money", {})
    assert isinstance(found, Asked)
