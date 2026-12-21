"""Payment statement routes: upload a bank statement, list and inspect reconciliation results."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.documents.pdf_check import MAX_BYTES
from app.identity.deps import Authed, ClockDep, DbDep
from app.payments import service
from app.platform.errors import AppError

router = APIRouter()


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ResolveMatchBody(StrictModel):
    caseId: str | None = Field(default=None, max_length=36)  # noqa: N815 - contract field name


@router.get("/payments/statements", name="list_payment_statements")
def list_statements(auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": service.list_statements(s, auth.ctx)}


@router.post("/payments/statements", status_code=201, name="upload_payment_statement")
def upload_statement(
    auth: Authed, db: DbDep, clock: ClockDep, file: Annotated[UploadFile, File()]
) -> dict[str, Any]:
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AppError("payload_too_large", "The file is too large.")
    return service.ingest_statement(db, auth.ctx, file.filename or "", data, now=clock)


@router.get("/payments/statements/{statement_id}", name="get_payment_statement")
def get_statement(statement_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return service.get_statement(s, auth.ctx, statement_id)


@router.put("/payments/transactions/{transaction_id}/match", name="resolve_payment_match")
def resolve_match(
    transaction_id: str, body: ResolveMatchBody, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    return service.resolve_match(db, auth.ctx, transaction_id, body.caseId, now=clock)
