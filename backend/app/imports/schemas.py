"""Request and response shapes for records read from a connected account."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrdersBody(StrictModel):
    orderIds: list[str] = Field(min_length=1, max_length=20)  # noqa: N815 - contract field names


class CompaniesBody(StrictModel):
    contactIds: list[str] = Field(min_length=1, max_length=50)  # noqa: N815


class InvoiceCaseBody(StrictModel):
    buyerId: str = Field(max_length=36)  # noqa: N815
    poReference: str = Field(max_length=200)  # noqa: N815 - the case allows 60


class OutsideOrder(BaseModel):
    orderId: str  # noqa: N815
    party: str
    reference: str
    orderedOn: str | None  # noqa: N815
    status: str


class OutsideOrders(BaseModel):
    orders: list[OutsideOrder]
    more: bool  # older ones exist that are not listed


class StockAdded(BaseModel):
    items: int
    leftOut: int  # noqa: N815 - items the account keeps no count of


class OutsideCompany(BaseModel):
    contactId: str  # noqa: N815
    name: str
    email: str | None
    alreadyAdded: bool  # noqa: N815


class OutsideCompanies(BaseModel):
    companies: list[OutsideCompany]
    more: bool


class CompaniesAdded(BaseModel):
    added: int
    skipped: list[str]  # the names that were here already


class OutsideInvoice(BaseModel):
    invoiceId: str  # noqa: N815
    invoiceNumber: str  # noqa: N815
    party: str
    buyerId: str | None  # noqa: N815 - the buyer with that name, when there is one
    poReference: str  # noqa: N815
    date: str | None
    total: str | None
    currency: str
    alreadyAdded: bool  # noqa: N815


class OutsideInvoices(BaseModel):
    invoices: list[OutsideInvoice]
    more: bool


class CaseAdded(BaseModel):
    caseId: str  # noqa: N815


class ReceiptsBody(StrictModel):
    month: str = Field(max_length=10)  # YYYY-MM
    receiptIds: list[str] = Field(min_length=1, max_length=500)  # noqa: N815


class OutsideReceipt(BaseModel):
    receiptId: str  # noqa: N815
    date: str
    amount: str
    direction: Literal["credit", "debit"]
    party: str
    reference: str
    # maybe: a receipt of the same amount is here from about the same day
    state: Literal["new", "added", "maybe"]


class OutsideReceipts(BaseModel):
    receipts: list[OutsideReceipt]
    leftOut: int  # noqa: N815 - rows that are not a receipt in rupees
    complete: bool  # the account may hold more receipts of this month


class ReceiptsAdded(BaseModel):
    statementId: str  # noqa: N815
    rowCount: int  # noqa: N815
    counts: dict[str, int]
