"""Step 9 (written first): the case state machine decisions, table driven (BR9.1 to BR9.5, BR2.5, BR4.4)."""

from __future__ import annotations

import pytest

from app.case.transitions import (
    ALL_STATES,
    REQUESTABLE,
    TransitionRefused,
    check_marker_can_be_set,
    document_change_target,
    outcome_effect,
    target_state,
    value_change_target,
)

STATES = [
    "new", "documents-ready", "values-review", "ready-for-checks", "checks-complete",
    "awaiting-approval", "sent", "accepted", "closed",
]  # fmt: skip


def test_state_list_matches_the_contract() -> None:
    assert list(ALL_STATES) == STATES


ALLOWED = [
    ("start-values-review", "documents-ready", "values-review"),
    ("mark-ready-for-checks", "values-review", "ready-for-checks"),
    ("complete-checks", "ready-for-checks", "checks-complete"),
    ("request-approval", "checks-complete", "awaiting-approval"),
    ("reject-approval", "awaiting-approval", "checks-complete"),
    ("void-approval", "awaiting-approval", "checks-complete"),
]


@pytest.mark.parametrize(("name", "state", "expected"), ALLOWED)
def test_every_allowed_transition(name: str, state: str, expected: str) -> None:
    assert target_state(name, state, "none") == expected


def test_allowed_table_is_exactly_the_documented_six() -> None:
    lifecycle = {"request-acceptance", "accept", "close", "reopen"}  # covered below
    rows = {(n, next(iter(f)), to) for n, (f, to) in REQUESTABLE.items() if n not in lifecycle}
    assert rows == set(ALLOWED)


@pytest.mark.parametrize(
    ("name", "state"),
    [(n, s) for n in REQUESTABLE for s in STATES if s not in REQUESTABLE[n][0]],
)
def test_every_refused_transition_from_a_wrong_state(name: str, state: str) -> None:
    with pytest.raises(TransitionRefused) as err:
        target_state(name, state, "none")
    assert err.value.reason == "not_allowed_from_state"


@pytest.mark.parametrize(
    ("name", "allowed", "target"),
    [
        ("request-acceptance", {"sent"}, "sent"),
        ("accept", {"sent"}, "accepted"),
        ("close", {"checks-complete", "sent", "accepted"}, "closed"),
        ("reopen", {"closed"}, "ready-for-checks"),
    ],
)
def test_lifecycle_actions_follow_the_state_table(
    name: str, allowed: set[str], target: str
) -> None:
    for state in STATES:
        if state in allowed:
            assert target_state(name, state, "none") == target
        else:
            with pytest.raises(TransitionRefused) as err:
                target_state(name, state, "none")
            assert err.value.reason == "not_allowed_from_state"


def test_unknown_transition_name_is_refused() -> None:
    with pytest.raises(TransitionRefused) as err:
        target_state("teleport", "new", "none")
    assert err.value.reason == "unknown_transition"


@pytest.mark.parametrize("marker", ["pending", "unknown"])
def test_no_requested_transition_while_a_send_marker_is_set(marker: str) -> None:
    with pytest.raises(TransitionRefused) as err:
        target_state("reject-approval", "awaiting-approval", marker)
    assert err.value.reason == f"send_marker_{marker}"


DOC_CHANGE = {
    "new": "documents-ready",
    "documents-ready": "documents-ready",
    "values-review": "values-review",
    "ready-for-checks": "ready-for-checks",
    "checks-complete": "ready-for-checks",
    "sent": "ready-for-checks",
}


@pytest.mark.parametrize("state", STATES)
def test_document_change_target_for_every_state(state: str) -> None:
    if state in DOC_CHANGE:
        assert document_change_target(state, "none") == DOC_CHANGE[state]
    else:  # awaiting-approval, accepted, closed
        with pytest.raises(TransitionRefused) as err:
            document_change_target(state, "none")
        assert err.value.reason == "not_allowed_from_state"


@pytest.mark.parametrize("marker", ["pending", "unknown"])
def test_document_change_refused_while_marker_set(marker: str) -> None:
    with pytest.raises(TransitionRefused) as err:
        document_change_target("checks-complete", marker)
    assert err.value.reason == f"send_marker_{marker}"


VALUE_CHANGE = {
    "documents-ready": "documents-ready",
    "values-review": "values-review",
    "ready-for-checks": "ready-for-checks",
    "checks-complete": "ready-for-checks",
    "awaiting-approval": "ready-for-checks",
    "sent": "ready-for-checks",
}


@pytest.mark.parametrize("state", STATES)
def test_value_change_target_for_every_state(state: str) -> None:
    if state in VALUE_CHANGE:
        assert value_change_target(state, "none") == VALUE_CHANGE[state]
    else:  # new, accepted, closed
        with pytest.raises(TransitionRefused):
            value_change_target(state, "none")


@pytest.mark.parametrize("marker", ["pending", "unknown"])
def test_value_change_refused_while_marker_set(marker: str) -> None:
    with pytest.raises(TransitionRefused) as err:
        value_change_target("awaiting-approval", marker)
    assert err.value.reason == f"send_marker_{marker}"


def test_marker_can_be_set_only_for_the_current_approval() -> None:
    check_marker_can_be_set(
        "awaiting-approval", "none", approval_content_version=3, content_version=3
    )
    with pytest.raises(TransitionRefused) as err:
        check_marker_can_be_set(
            "awaiting-approval", "none", approval_content_version=2, content_version=3
        )
    assert err.value.reason == "content_version_mismatch"
    with pytest.raises(TransitionRefused) as err:
        check_marker_can_be_set(
            "checks-complete", "none", approval_content_version=3, content_version=3
        )
    assert err.value.reason == "not_allowed_from_state"
    with pytest.raises(TransitionRefused) as err:
        check_marker_can_be_set(
            "awaiting-approval", "pending", approval_content_version=3, content_version=3
        )
    assert err.value.reason == "send_marker_pending"


@pytest.mark.parametrize(
    ("outcome", "state", "marker"),
    [("sent", "sent", "none"), ("failed", "checks-complete", "none"), ("unknown", None, "unknown")],
)
def test_send_outcome_effects_for_the_pending_approval(
    outcome: str, state: str | None, marker: str
) -> None:
    assert outcome_effect("pending", "A1", "A1", outcome) == (state, marker)


def test_unknown_marker_can_later_be_resolved() -> None:
    assert outcome_effect("unknown", "A1", "A1", "sent") == ("sent", "none")
    assert outcome_effect("unknown", "A1", "A1", "failed") == ("checks-complete", "none")


def test_duplicate_or_stale_outcomes_are_refused() -> None:
    with pytest.raises(TransitionRefused) as err:
        outcome_effect("none", "A1", "A1", "sent")  # already recorded
    assert err.value.reason == "outcome_already_recorded"
    with pytest.raises(TransitionRefused) as err:
        outcome_effect("none", "A1", "A2", "sent")  # not this case's approval
    assert err.value.reason == "approval_mismatch"
    with pytest.raises(TransitionRefused) as err:
        outcome_effect("pending", "A1", "A2", "sent")
    assert err.value.reason == "approval_mismatch"
    with pytest.raises(TransitionRefused) as err:
        outcome_effect("unknown", "A1", "A1", "unknown")
    assert err.value.reason == "outcome_already_recorded"
    with pytest.raises(TransitionRefused) as err:
        outcome_effect("none", None, "A1", "sent")  # no approval was ever pending
    assert err.value.reason == "approval_mismatch"
