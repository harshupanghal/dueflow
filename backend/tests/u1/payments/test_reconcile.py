"""Payment Intelligence: bank-transaction-to-case reconciliation (pure, no I/O, no AI)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.payments.reconcile import (
    CaseCandidate,
    MatchResult,
    recheck,
    reconcile,
    status_for_case,
)

C1 = CaseCandidate("c1", "C-000001", "INV-100", Decimal("50000.00"), date(2026, 1, 1))
C2 = CaseCandidate("c2", "C-000002", "INV-200", Decimal("75000.00"), date(2026, 1, 10))


def test_reference_match_with_equal_amount_is_matched() -> None:
    r = reconcile(Decimal("50000.00"), date(2026, 1, 5), "Payment ref INV-100 received", [C1, C2])
    assert (r.status, r.case_id) == ("matched", "c1")
    assert r.compared_values["invoiceTotal"] == "50000.00"


def test_reference_match_with_different_amount_is_amount_mismatch() -> None:
    r = reconcile(Decimal("49000.00"), date(2026, 1, 5), "Settling INV-100 partially", [C1, C2])
    assert (r.status, r.case_id) == ("amount-mismatch", "c1")
    assert r.compared_values["invoiceTotal"] == "50000.00"


def test_amount_and_date_fallback_when_no_reference_match() -> None:
    r = reconcile(Decimal("75000.00"), date(2026, 1, 20), "NEFT payment", [C1, C2])
    assert (r.status, r.case_id) == ("matched", "c2")


def test_amount_and_date_fallback_outside_window_is_unmatched() -> None:
    r = reconcile(Decimal("75000.00"), date(2026, 3, 20), "NEFT payment", [C1, C2])
    assert r.status == "unmatched"


def test_no_candidates_is_unmatched() -> None:
    r = reconcile(Decimal("1.00"), date(2026, 1, 1), None, [])
    assert (r.status, r.case_id) == ("unmatched", None)
    assert r.compared_values == {"transactionAmount": "1.00"}


def test_reference_naming_two_cases_is_ambiguous() -> None:
    both = CaseCandidate("c3", "C-000003", "INV-100", Decimal("1.00"), date(2026, 1, 1))
    r = reconcile(Decimal("1.00"), date(2026, 1, 1), "INV-100 settlement", [C1, both])
    assert r.status == "ambiguous" and r.case_id is None
    assert r.compared_values["candidateCount"] == "2"
    assert r.compared_values["candidateCases"] == "C-000001,C-000003"
    assert r.compared_values["candidateCaseIds"] == "c1,c3"


def test_ambiguous_candidate_ids_follow_the_same_order_as_case_numbers() -> None:
    reordered = CaseCandidate("z9", "C-000000", "INV-100", Decimal("1.00"), date(2026, 1, 1))
    r = reconcile(Decimal("1.00"), date(2026, 1, 1), "INV-100 settlement", [C1, reordered])
    assert r.compared_values["candidateCases"] == "C-000000,C-000001"
    assert r.compared_values["candidateCaseIds"] == "z9,c1"


def test_amount_and_date_fallback_matching_two_cases_is_ambiguous() -> None:
    same = CaseCandidate("c4", "C-000004", "INV-999", Decimal("50000.00"), date(2026, 1, 2))
    r = reconcile(Decimal("50000.00"), date(2026, 1, 5), None, [C1, same])
    assert r.status == "ambiguous"


def test_reference_match_with_unknown_invoice_total_is_amount_mismatch() -> None:
    unresolved = CaseCandidate("c5", "C-000005", "INV-300", None, None)
    r = reconcile(Decimal("1.00"), date(2026, 1, 1), "INV-300", [unresolved])
    assert r.status == "amount-mismatch" and r.case_id == "c5"
    assert r.compared_values["invoiceTotal"] == "unknown"


def test_reference_match_is_case_insensitive() -> None:
    r = reconcile(Decimal("50000.00"), date(2026, 1, 5), "ref inv-100 noted", [C1])
    assert r.status == "matched"


def test_candidate_with_no_invoice_number_is_never_a_reference_match() -> None:
    no_ref = CaseCandidate("c6", "C-000006", None, Decimal("50000.00"), date(2026, 1, 1))
    r = reconcile(Decimal("1.00"), date(2026, 1, 1), "anything at all", [no_ref])
    assert r.status == "unmatched"


def test_status_for_case_matches_on_exact_amount() -> None:
    status, shown = status_for_case(Decimal("500.00"), Decimal("500.00"))
    assert status == "matched"
    assert shown == {"transactionAmount": "500.00", "invoiceTotal": "500.00"}


def test_status_for_case_mismatches_on_different_amount() -> None:
    status, shown = status_for_case(Decimal("499.00"), Decimal("500.00"))
    assert status == "amount-mismatch"
    assert shown == {"transactionAmount": "499.00", "invoiceTotal": "500.00"}


def test_status_for_case_with_unknown_invoice_total_is_amount_mismatch() -> None:
    status, shown = status_for_case(Decimal("499.00"), None)
    assert status == "amount-mismatch"
    assert shown == {"transactionAmount": "499.00", "invoiceTotal": "unknown"}


def test_recheck_leaves_what_a_person_decided_but_compares_the_amount_again() -> None:
    now = CaseCandidate("c1", "C-1", "INV-1", Decimal("70.00"), date(2026, 1, 1))
    day = date(2026, 1, 5)
    old = MatchResult("matched", "c1", {"transactionAmount": "50.00", "invoiceTotal": "50.00"})

    def again(current: MatchResult, *, decided: bool, reference: str = "x") -> MatchResult:
        return recheck(Decimal("50.00"), day, reference, current, [now], decided=decided)

    chosen = again(old, decided=True)
    assert (chosen.status, chosen.case_id) == ("amount-mismatch", "c1")
    assert chosen.compared_values["invoiceTotal"] == "70.00"
    assert again(old, decided=False).status == "unmatched"  # nothing names or equals the invoice
    assert again(old, decided=False, reference="INV-1").status == "amount-mismatch"
    for kept in (
        MatchResult("unmatched", None, {}),
        MatchResult("split", None, {"unallocated": "0.00"}),
        MatchResult("matched", "being-deleted", {}),
    ):
        assert again(kept, decided=True, reference="INV-1") == kept
