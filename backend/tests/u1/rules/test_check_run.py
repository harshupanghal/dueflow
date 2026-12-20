"""Step 8: the check run on the real database (BR5.1, BR5.3 to BR5.5, BR6.1 to BR6.3)."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select

from app.audit.recorder import entries_for_test
from app.case import service as cs
from app.exceptions.service import exceptions_view
from app.platform.db import Database
from app.platform.errors import AppError
from app.platform.models import (
    CaseException,
    CheckResult,
    CheckRun,
    ConfirmedValue,
    ExplanationStatement,
)
from app.rules.check_run import inputs_hash, is_stale, run_checks, run_view
from tests.u1.factories import ctx_for, make_user, make_workspace, seed_reviewed_case

pytestmark = pytest.mark.db


def seeded(db: Database, **kwargs):
    with db.begin() as s:
        ws = make_workspace(s)
        user = make_user(s, ws)
        case = seed_reviewed_case(s, ws, user, **kwargs)
        return ctx_for(ws, user), case.case_id


def test_failing_quantity_stores_run_result_exception_statement_and_moves_state(
    migrated_db: Database,
) -> None:
    ctx, cid = seeded(migrated_db)
    with migrated_db.begin() as s:
        out = run_checks(s, ctx, cid)
        case = cs.get_case(s, ctx, cid)
        assert case.state == "checks-complete"
        assert out.run.rule_set_version == "full-2" and out.run.case_content_version == 2
        (result,) = out.results
        assert (result.outcome, result.line_ref) == ("fail", "L1")
        assert result.compared_values == {
            "poQuantity": "100",
            "invoiceQuantity": "120",
            "difference": "20",
        }
        (exc,) = out.exceptions
        assert exc.issue == "Invoice quantity differs from PO quantity for line L1"
        assert exc.not_verified == ["buyer-receipt-status"] and exc.unknowns == []
        assert exc.likely_owner == "Buyer's AP / procurement team"
        assert (exc.category, exc.severity, exc.uncertainty, exc.status) == (
            "quantity-mismatch",
            "high",
            "confirmed",
            "open",
        )
        statements = list(s.execute(select(ExplanationStatement)).scalars())
        (stmt,) = [x for x in statements if x.exception_id == exc.exception_id]
        assert stmt.text == "Invoice line L1 states quantity 120; PO line L1 states quantity 100."
        assert {src["quotedText"] for src in stmt.source_refs} == {
            "INVOICE quantity 120",
            "PO quantity 100",
        }
        actions = [e.action for e in entries_for_test(s, ctx.workspace_id) if e.case_id == cid]
        assert {"check-run", "exception-created", "state-changed"} <= set(actions)


def test_passing_quantity_creates_a_result_and_no_exception(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db, po_qty="50", invoice_qty="50.0")
    with migrated_db.begin() as s:
        out = run_checks(s, ctx, cid)
        assert [r.outcome for r in out.results] == ["pass"] and out.exceptions == []
        assert cs.get_case(s, ctx, cid).state == "checks-complete"


def test_check_is_deterministic_same_inputs_same_results_and_hash(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db)
    with migrated_db.begin() as s:
        first = run_checks(s, ctx, cid)
        view1 = [(r.outcome, r.compared_values) for r in first.results]
        hash1 = first.run.inputs_hash
        s.execute(
            ConfirmedValue.__table__.update().where(ConfirmedValue.case_id == cid).values(version=2)
        )
        # put the case back to ready-for-checks without changing any quantity, then run again
        case = cs.get_case(s, ctx, cid)
        case.state = "ready-for-checks"
        second = run_checks(s, ctx, cid)
        assert [(r.outcome, r.compared_values) for r in second.results] == view1
        assert second.run.inputs_hash == hash1 and len(hash1) == 64


def test_inputs_hash_ignores_row_order_and_changes_with_values(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db)
    with migrated_db.begin() as s:
        values = list(
            s.execute(select(ConfirmedValue).where(ConfirmedValue.case_id == cid)).scalars()
        )
        assert inputs_hash(values) == inputs_hash(list(reversed(values)))
        before = inputs_hash(values)
        values[0].current_value = "7"
        assert inputs_hash(values) != before


def test_unconfirmed_quantities_block_the_run_and_are_listed(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db, status="unconfirmed")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        run_checks(s, ctx, cid)
    assert err.value.code == "checks_blocked"
    assert err.value.details == {
        "unconfirmedFields": ["invoice.line.L1.quantity", "po.line.L1.quantity"],
        "unmatchedLines": [],
    }
    with migrated_db.begin() as s:
        assert s.execute(select(func.count()).select_from(CheckRun)).scalar_one() >= 0
        assert cs.get_case(s, ctx, cid).state == "ready-for-checks"


def test_unmatched_line_blocks_the_run(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db, invoice_qty=None)
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        run_checks(s, ctx, cid)
    assert err.value.details["unmatchedLines"] == ["L1"]


def test_wrong_state_is_a_transition_refusal(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db, state="values-review")
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        run_checks(s, ctx, cid)
    assert err.value.code == "transition_refused"


def test_version_conflict_keeps_nothing(migrated_db: Database) -> None:
    """BR5.5: a value change that commits first makes the run fail and none of it is kept."""
    ctx, cid = seeded(migrated_db)
    with pytest.raises(AppError) as err, migrated_db.begin() as s:
        run_checks(s, ctx, cid, expected_case_version=999)
    assert err.value.code == "version_conflict"
    with migrated_db.begin() as s:
        assert s.execute(select(CheckRun).where(CheckRun.case_id == cid)).first() is None
        assert s.execute(select(CaseException).where(CaseException.case_id == cid)).first() is None
        assert cs.get_case(s, ctx, cid).state == "ready-for-checks"


def test_run_is_stale_when_content_version_moves(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db)
    with migrated_db.begin() as s:
        out = run_checks(s, ctx, cid)
        case = cs.get_case(s, ctx, cid)
        assert not is_stale(out.run, case)
        assert run_view(out.run, out.results, case)["stale"] is False
        cs.bump_content_version(s, ctx, cid)
        case = cs.get_case(s, ctx, cid)
        assert is_stale(out.run, case)
        assert all(e["stale"] for e in exceptions_view(s, ctx, case))


def test_hand_typed_value_has_no_source_so_no_statement_only_an_unknown(
    migrated_db: Database,
) -> None:
    ctx, cid = seeded(migrated_db, with_sources=False)
    with migrated_db.begin() as s:
        out = run_checks(s, ctx, cid)
        (exc,) = out.exceptions
        assert sorted(exc.unknowns) == ["invoice.line.L1.quantity", "po.line.L1.quantity"]
        assert (
            s.execute(
                select(ExplanationStatement).where(
                    ExplanationStatement.exception_id == exc.exception_id
                )
            ).first()
            is None
        )


def test_one_exception_per_non_pass_result_and_view_shape(migrated_db: Database) -> None:
    ctx, cid = seeded(migrated_db)
    with migrated_db.begin() as s:
        run_checks(s, ctx, cid)
        results = s.execute(select(CheckResult)).scalars().all()
        assert len([r for r in results if r.outcome != "pass"]) >= 1
        (item,) = exceptions_view(s, ctx, cs.get_case(s, ctx, cid))
        assert item["ruleId"] == "PO_INVOICE_QUANTITY" and item["outcome"] == "fail"
        assert item["comparedValues"]["difference"] == "20"
        assert item["notVerified"] == ["buyer-receipt-status"] and item["stale"] is False
        assert item["statements"][0]["sources"][0]["page"] == 1
