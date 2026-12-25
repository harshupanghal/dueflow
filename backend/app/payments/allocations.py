"""One bank receipt split across several cases by a person (roadmap phase 1, partial allocations).

A receipt is linked to one case (``PaymentMatch.case_id``) or split (status ``split``, no
``case_id``, one ``PaymentAllocation`` per case), never both, so no money is counted twice. The
parts are typed, never proposed; they may add up to less than the receipt, and what is left is
always reported. Callers hold the match row's lock.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.case import service as case_service
from app.payments.adjustment_rules import parse_amount
from app.payments.allocation_rules import unallocated
from app.platform.context import WorkspaceContext, new_id
from app.platform.errors import validation_failed
from app.platform.models import BankTransaction, Case, PaymentAllocation, PaymentMatch

MAX_PARTS = 20


def clear(session: Session, transaction_id: str) -> None:
    session.execute(
        delete(PaymentAllocation).where(PaymentAllocation.transaction_id == transaction_id)
    )


def split_values(receipt: Decimal, parts: Sequence[Decimal]) -> dict[str, str]:
    left = unallocated(receipt, parts)
    if left is None:
        raise validation_failed("allocations", "The parts add up to more than was received.")
    return {"transactionAmount": f"{receipt:.2f}", "unallocated": f"{left:.2f}"}


def split(
    session: Session,
    ctx: WorkspaceContext,
    txn: BankTransaction,
    match: PaymentMatch,
    parts: Sequence[tuple[str, str]],
) -> None:
    """Replace whatever the receipt was linked to with ``parts`` (case id, amount as typed)."""
    if not 1 <= len(parts) <= MAX_PARTS:
        raise validation_failed("allocations", f"Choose between 1 and {MAX_PARTS} cases.")
    if len({case_id for case_id, _ in parts}) != len(parts):
        raise validation_failed("allocations", "Choose each case only once.")
    amounts: dict[str, Decimal] = {}
    for case_id, typed in parts:
        amount = parse_amount(typed)
        if amount is None:
            raise validation_failed(
                "allocations", "Enter each amount in digits, for example 1180.50."
            )
        amounts[case_id] = amount
    compared = split_values(txn.amount, list(amounts.values()))
    for case_id in sorted(amounts):  # one lock order, so two splits cannot block each other
        case_service.get_case(session, ctx, case_id, for_update=True)
    clear(session, txn.transaction_id)
    session.add_all(
        PaymentAllocation(
            allocation_id=new_id(),
            workspace_id=ctx.workspace_id,
            transaction_id=txn.transaction_id,
            case_id=case_id,
            amount=amount,
        )
        for case_id, amount in amounts.items()
    )
    match.case_id = None
    match.status = "split"
    match.compared_values = compared


def shares(
    session: Session, ctx: WorkspaceContext, transaction_ids: Sequence[str]
) -> dict[str, list[dict[str, Any]]]:
    """Each split receipt's parts, by transaction, in case-number order."""
    found: dict[str, list[dict[str, Any]]] = {}
    rows = session.execute(
        select(PaymentAllocation, Case.case_number)
        .join(Case, Case.case_id == PaymentAllocation.case_id)
        .where(
            PaymentAllocation.workspace_id == ctx.workspace_id,
            PaymentAllocation.transaction_id.in_(transaction_ids),
        )
        .order_by(Case.case_number)
    ).all()
    for part, case_number in rows:
        found.setdefault(part.transaction_id, []).append(
            {"caseId": part.case_id, "caseNumber": case_number, "amount": f"{part.amount:.2f}"}
        )
    return found
