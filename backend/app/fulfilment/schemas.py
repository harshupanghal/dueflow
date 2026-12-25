"""Typed requests and responses of the customer-order routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MilestoneKind = Literal["material-ready", "production-done", "inspection-done"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PlannedStep(StrictModel):
    kind: MilestoneKind
    dueOn: str | None = Field(default=None, max_length=40)  # noqa: N815 - contract field name
    doneOn: str | None = Field(default=None, max_length=40)  # noqa: N815 - up to today


class PlanBody(StrictModel):
    dueOn: str | None = Field(default=None, max_length=40)  # noqa: N815
    milestones: list[PlannedStep] = Field(max_length=3)


class AssigneeBody(StrictModel):
    userId: str | None = Field(default=None, max_length=36)  # noqa: N815


class SentLine(StrictModel):
    item: str = Field(max_length=60)
    quantity: str = Field(max_length=40)  # plain digits, at most 3 decimal places


class DispatchBody(StrictModel):
    dispatchedOn: str = Field(max_length=40)  # noqa: N815 - from the order date up to today
    reference: str | None = Field(default=None, max_length=500)  # the service allows 60
    lines: list[SentLine] = Field(max_length=200)


class DeliveryBody(StrictModel):
    deliveredOn: str | None = Field(default=None, max_length=40)  # noqa: N815 - null takes it back
    reference: str | None = Field(default=None, max_length=500)  # the service allows 60


class SuppliesBody(StrictModel):
    orderIds: list[str] = Field(max_length=100)  # noqa: N815 - the service allows 20


class Assignee(BaseModel):
    userId: str  # noqa: N815
    email: str


class AttentionReason(BaseModel):
    kind: Literal[
        "dispatch-overdue", "delivery-unconfirmed", "milestone-overdue", "milestone-after-due",
        "material-short", "supply-overdue", "supply-late", "capacity-short",
    ]  # fmt: skip
    subject: str | None  # the step, item, purchase-order number or work centre it is about
    days: int | None
    quantity: str | None


class SalesOrderSummary(BaseModel):
    salesOrderId: str  # noqa: N815
    buyerId: str  # noqa: N815
    buyerName: str  # noqa: N815
    reference: str
    orderedOn: str  # noqa: N815
    dueOn: str | None  # noqa: N815 - the promised delivery date
    assignee: Assignee | None
    itemCount: int  # noqa: N815
    itemsDispatched: int  # noqa: N815 - items sent in full
    deliveredOn: str | None  # noqa: N815 - when the last item was delivered in full
    state: Literal["attention", "unknown", "clear", "delivered"]
    reasons: list[AttentionReason]
    unknowns: list[Literal["due-date", "assignee", "supply-date", "shared-stock"]]


class SalesOrderList(BaseModel):
    today: str
    items: list[SalesOrderSummary]


class SalesOrderLine(BaseModel):
    item: str
    description: str | None
    unit: str | None
    ordered: str
    dispatched: str
    delivered: str
    outstanding: str  # still to dispatch; negative when more was sent than ordered
    fileRow: int  # noqa: N815
    source: str


class MilestoneView(BaseModel):
    kind: MilestoneKind
    dueOn: str | None  # noqa: N815
    doneOn: str | None  # noqa: N815


class DispatchLine(BaseModel):
    item: str
    quantity: str


class DispatchView(BaseModel):
    dispatchId: str  # noqa: N815
    dispatchedOn: str  # noqa: N815
    reference: str | None
    deliveredOn: str | None  # noqa: N815
    proofReference: str | None  # noqa: N815
    lines: list[DispatchLine]


class MaterialView(BaseModel):
    item: str
    description: str | None
    unit: str | None
    needed: str
    available: str  # its share of the stock count, or what its own list says
    counted: str | None  # the whole stock count; null when the count does not name the item
    shared: bool  # another order needs it too and there is no count to share between them
    arrived: str  # its share of what was received after the count or list
    coming: str  # its share of what the linked purchase orders still owe
    short: str
    status: Literal["ready", "coming", "short"]
    fileRow: int  # noqa: N815


class MaterialsView(BaseModel):
    asOf: str  # noqa: N815
    settledOn: str | None  # noqa: N815 - material was ready or used after this list
    fileName: str  # noqa: N815
    items: list[MaterialView]


class PlacedOrderView(BaseModel):
    orderId: str  # noqa: N815
    purchaseId: str  # noqa: N815
    vendorName: str  # noqa: N815
    reference: str
    orderedOn: str  # noqa: N815
    status: Literal["waiting", "part-received", "received"]
    timing: Literal["on-time", "late", "overdue", "due", "no-date"]
    expectedOn: str | None  # noqa: N815
    completedOn: str | None  # noqa: N815
    daysLate: int | None  # noqa: N815


class PlacedOrderList(BaseModel):
    items: list[PlacedOrderView]


class InvoiceCase(BaseModel):
    caseId: str  # noqa: N815
    caseNumber: str  # noqa: N815
    invoiceNumber: str | None  # noqa: N815
    state: str


class SalesOrderView(SalesOrderSummary):
    today: str
    fileName: str  # noqa: N815
    lines: list[SalesOrderLine]
    milestones: list[MilestoneView]
    dispatches: list[DispatchView]
    materials: MaterialsView | None
    supplies: list[PlacedOrderView]
    cases: list[InvoiceCase]
    allowedActions: list[Literal["assign-others"]]  # noqa: N815 - what this person may do here


class TallyOrderLine(BaseModel):
    item: str
    unit: str
    quantity: str


class TallyOrderDraft(BaseModel):
    party: str  # as Tally names it
    buyerId: str | None  # noqa: N815 - the buyer with that name, when there is one
    reference: str
    orderedOn: str | None  # noqa: N815
    dueOn: str | None  # noqa: N815 - null when the lines have no date or different ones
    lines: list[TallyOrderLine]
    alreadyAdded: bool  # noqa: N815
    problem: str | None  # why it cannot be added from the file


class TallyDraft(BaseModel):
    """Sales orders found in a Tally export. Nothing of it is saved."""

    fileName: str  # noqa: N815
    orders: list[TallyOrderDraft]
