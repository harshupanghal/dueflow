"""Typed requests and responses of the compliance document routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DocumentType = Literal["po", "invoice", "delivery-evidence", "buyer-receipt"]
Standing = Literal["missing", "expired", "not-started", "unknown", "expiring", "valid"]


class RecordBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(max_length=500)  # the service allows 120
    vendorName: str = Field(default="", max_length=500)  # noqa: N815 - empty: the workspace itself
    remindDays: int = Field(default=30, ge=1, le=365)  # noqa: N815


class CaseDocumentsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documents: list[DocumentType] = Field(max_length=4)


class CopyView(BaseModel):
    copyId: str  # noqa: N815
    fileName: str  # noqa: N815
    number: str | None
    validFrom: str | None  # noqa: N815
    expiresOn: str | None  # noqa: N815
    noExpiry: bool  # noqa: N815
    addedAt: str  # noqa: N815


class RecordView(BaseModel):
    requiredId: str  # noqa: N815
    name: str
    vendorName: str | None  # noqa: N815
    remindDays: int  # noqa: N815
    status: Standing
    on: str | None  # the day it ends, ended or starts
    days: int | None  # from today; negative when past
    copies: list[CopyView]


class FindingView(BaseModel):
    kind: Literal[
        "missing-document",
        "reference-differs",
        "date-order",
        "invoice-number-reused",
        "same-file",
    ]
    text: str
    otherCaseId: str | None  # noqa: N815
    unconfirmed: bool  # rests on a value AI read and nobody confirmed


class CaseReadiness(BaseModel):
    caseId: str  # noqa: N815
    caseNumber: str  # noqa: N815
    buyerName: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    invoiceDate: str | None  # noqa: N815
    findings: list[FindingView]
    openExceptions: int  # noqa: N815
    unread: list[str]


class CasesView(BaseModel):
    requiredDocuments: list[DocumentType]  # noqa: N815
    chosen: bool
    periodFrom: str | None  # noqa: N815
    periodTo: str | None  # noqa: N815
    caseCount: int  # noqa: N815
    undatedCount: int  # noqa: N815
    cases: list[CaseReadiness]


class RecordsView(BaseModel):
    today: str
    records: list[RecordView]
