"""Payment routes: upload a bank statement, inspect and resolve its reconciliation, see what
one case is owed, and record its credit notes and deductions."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.payments import service
from app.payments.adjustments import record_adjustment, remove_adjustment
from app.payments.case_view import case_payments
from app.payments.ingest import ingest_statement
from app.payments.receivables import receivables
from app.payments.recheck import outdated, recheck_statement
from app.rules.dates import india_today

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


PaymentStatus = Literal["unpaid", "part-paid", "paid", "settled", "overpaid", "total-unknown"]


class CasePayment(BaseModel):
    transactionId: str  # noqa: N815 - contract field name
    statementId: str  # noqa: N815
    statementName: str  # noqa: N815
    date: str
    amount: str
    splitFrom: str | None  # noqa: N815 - the whole receipt, when only a part is this case's
    reference: str | None
    linkedBy: Literal["reconciliation", "person"]  # noqa: N815


class CaseAdjustment(BaseModel):
    adjustmentId: str  # noqa: N815
    kind: Literal["credit-note", "tds", "buyer-deduction"]
    amount: str
    date: str
    reference: str | None
    note: str | None


class CasePayments(BaseModel):
    caseId: str  # noqa: N815
    status: PaymentStatus
    invoiceTotal: str | None  # noqa: N815
    received: str
    adjusted: str
    outstanding: str | None
    payments: list[CasePayment]
    adjustments: list[CaseAdjustment]


class ReceivableItem(BaseModel):
    caseId: str  # noqa: N815 - contract field name
    caseNumber: str  # noqa: N815
    buyerName: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    invoiceDate: str | None  # noqa: N815
    invoiceTotal: str | None  # noqa: N815
    received: str
    adjusted: str
    outstanding: str | None
    status: PaymentStatus
    ageDays: int | None  # noqa: N815 - days since the invoice date, only while money is due
    ageBucket: Literal["0-30", "31-60", "61-90", "90+"] | None  # noqa: N815


class ReceivablesSummary(BaseModel):
    invoiced: str
    received: str
    adjusted: str
    outstanding: str
    overpaid: str
    unagedOutstanding: str  # noqa: N815
    outstandingByAge: dict[str, str]  # noqa: N815
    counts: dict[str, int]


class Receivables(BaseModel):
    today: str
    summary: ReceivablesSummary
    items: list[ReceivableItem]


class AdjustmentBody(StrictModel):
    kind: str = Field(max_length=40)  # credit-note | tds | buyer-deduction
    amount: str = Field(max_length=40)  # plain digits, at most 2 decimal places
    date: str = Field(max_length=40)  # YYYY-MM-DD, not in the future
    reference: str | None = Field(default=None, max_length=500)  # the service allows 100
    note: str | None = Field(default=None, max_length=1000)  # the service allows 500


class AllocationPart(StrictModel):
    caseId: str = Field(max_length=36)  # noqa: N815
    amount: str = Field(max_length=40)  # plain digits, at most 2 decimal places


class SplitBody(StrictModel):
    allocations: list[AllocationPart] = Field(max_length=100)  # the service allows 1 to 20


class ResolveMatchBody(StrictModel):
    caseId: str | None = Field(default=None, max_length=36)  # noqa: N815 - contract field name


@router.get("/payments/statements", name="list_payment_statements")
def list_statements(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": service.list_statements(s, auth.ctx)}


@router.post(
    "/payments/statements", status_code=201, name="upload_payment_statement", max_body_size=ONE_FILE
)
def upload_statement(
    auth: Authed, db: DbDep, clock: ClockDep, file: Annotated[UploadFile, File()]
) -> dict[str, Any]:
    return ingest_statement(db, auth.ctx, file.filename or "", file_bytes(file), now=clock)


@router.get("/payments/statements/{statement_id}", name="get_payment_statement")
def get_statement(statement_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        view = service.get_statement(s, auth.ctx, statement_id)
        return {**view, "outdated": outdated(s, auth.ctx, statement_id)}


@router.post("/payments/statements/{statement_id}/recheck", name="recheck_payment_statement")
def post_recheck(statement_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    recheck_statement(db, auth.ctx, statement_id, now=clock)
    return get_statement(statement_id, auth, db)


@router.put("/payments/transactions/{transaction_id}/match", name="resolve_payment_match")
def resolve_match(
    transaction_id: str, body: ResolveMatchBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    return service.resolve_match(db, auth.ctx, transaction_id, body.caseId, now=clock)


@router.put("/payments/transactions/{transaction_id}/allocations", name="split_payment")
def split_payment(
    transaction_id: str, body: SplitBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    parts = [(p.caseId, p.amount) for p in body.allocations]
    return service.split_match(db, auth.ctx, transaction_id, parts, now=clock)


@router.get("/cases/{case_id}/payments", response_model=CasePayments, name="get_case_payments")
def get_case_payments(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return case_payments(s, auth.ctx, case_id)


@router.post(
    "/cases/{case_id}/adjustments",
    status_code=201,
    response_model=CasePayments,
    name="record_case_adjustment",
)
def post_adjustment(
    case_id: str, body: AdjustmentBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        record_adjustment(
            s, auth.ctx, case_id, kind=body.kind, amount=body.amount, adjusted_on=body.date,
            reference=body.reference, note=body.note, now=clock,
        )  # fmt: skip
        return case_payments(s, auth.ctx, case_id)


@router.delete(
    "/cases/{case_id}/adjustments/{adjustment_id}",
    response_model=CasePayments,
    name="remove_case_adjustment",
)
def delete_adjustment(
    case_id: str, adjustment_id: str, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    with db.begin() as s:
        remove_adjustment(s, auth.ctx, case_id, adjustment_id, now=clock)
        return case_payments(s, auth.ctx, case_id)


@router.get("/payments/receivables", response_model=Receivables, name="get_receivables")
def get_receivables(
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    status: str | None = Query(default=None, max_length=20),
) -> dict[str, Any]:
    with db.begin() as s:
        return receivables(s, auth.ctx, today=india_today(clock()), status=status)
