"""Typed responses of the overview routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.compliance.schemas import Standing
from app.fulfilment.schemas import AttentionReason
from app.payments.router import ReceivablesSummary

PeriodName = Literal[
    "all", "this-month", "last-month", "last-3-months", "this-year", "last-year"
]  # fmt: skip


class OrderRef(BaseModel):
    salesOrderId: str  # noqa: N815
    reference: str
    buyerName: str  # noqa: N815


class WaitingOrder(OrderRef):
    dueOn: str | None  # noqa: N815
    reasons: list[AttentionReason]


class WaitingCase(BaseModel):
    caseId: str  # noqa: N815
    caseNumber: str  # noqa: N815
    buyerName: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    issues: list[str]  # open exceptions of the last check run
    waiting: Literal["approval", "send-result"] | None


class WaitingReceipts(BaseModel):
    statementId: str  # noqa: N815
    fileName: str  # noqa: N815
    count: int
    amount: str


class WaitingPurchase(BaseModel):
    orderId: str  # noqa: N815
    purchaseId: str  # noqa: N815
    reference: str
    vendorName: str  # noqa: N815
    daysLate: int  # noqa: N815


class WaitingRecord(BaseModel):
    requiredId: str  # noqa: N815
    name: str
    vendorName: str | None  # noqa: N815
    status: Standing
    on: str | None
    days: int | None


class InboxView(BaseModel):
    today: str
    orders: list[WaitingOrder]
    cases: list[WaitingCase]
    receipts: list[WaitingReceipts]
    purchases: list[WaitingPurchase]
    records: list[WaitingRecord]


class CustomerInvoice(BaseModel):
    caseId: str  # noqa: N815
    caseNumber: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    total: str | None  # null until a person confirms it
    outstanding: str | None
    daysToPay: int | None  # noqa: N815
    exceptions: int


class CustomerView(BaseModel):
    buyerId: str  # noqa: N815
    name: str
    invoiced: str
    invoicedShare: str | None  # noqa: N815 - percent
    outstanding: str
    outstandingShare: str | None  # noqa: N815 - percent
    unknownTotals: int  # noqa: N815
    paidCount: int  # noqa: N815
    typicalDaysToPay: str | None  # noqa: N815 - the median; null with too few paid invoices
    checked: int
    withExceptions: int  # noqa: N815
    invoices: list[CustomerInvoice]


class PricedOrderRef(BaseModel):
    purchaseId: str  # noqa: N815
    reference: str
    vendorName: str  # noqa: N815
    orderedOn: str  # noqa: N815
    unitPrice: str  # noqa: N815


class PriceMove(BaseModel):
    item: str
    unit: str | None
    changePercent: str  # noqa: N815
    extraCost: str  # noqa: N815 - of the last order against the price before; negative when cheaper
    quantity: str
    last: PricedOrderRef
    before: PricedOrderRef


class MarginView(OrderRef):
    invoiced: str  # taxable value of its invoices
    material: str  # needed quantities at the last purchase price
    left: str
    materialShare: str | None  # noqa: N815 - percent


class LeftOut(BaseModel):
    reason: Literal["not-sent", "no-material-list", "no-price", "no-invoice-value"]
    orders: list[OrderRef]


class MarginsView(BaseModel):
    orders: list[MarginView]
    leftOut: list[LeftOut]  # noqa: N815


class RecordRef(BaseModel):
    type: Literal["case", "order", "purchase"]
    id: str
    label: str


class RepeatView(BaseModel):
    kind: Literal["exception", "missing-document", "supplier-late", "step-late", "sent-late"]
    subject: str
    who: str | None
    count: int
    outOf: int  # noqa: N815
    records: list[RecordRef]


class PeriodView(BaseModel):
    name: PeriodName
    first: str | None  # null for all time
    last: str | None


class PatternsView(BaseModel):
    today: str
    period: PeriodView
    undated: int  # cases left out of the period because their invoice date is not confirmed
    minHistory: int  # noqa: N815 - paid invoices needed before a typical time to pay is given
    cash: ReceivablesSummary
    customers: list[CustomerView]
    prices: list[PriceMove]
    margins: MarginsView
    repeats: list[RepeatView]


class MonthView(BaseModel):
    month: str  # YYYY-MM
    invoiced: str
    invoices: int
    received: str
    supplierDue: int  # noqa: N815 - supplier orders whose date came in this month
    supplierLate: int  # noqa: N815
    dispatchDue: int  # noqa: N815
    dispatchLate: int  # noqa: N815


class TrendsView(BaseModel):
    today: str
    undatedInvoices: int  # noqa: N815 - no confirmed total or date, so in no month
    months: list[MonthView]
