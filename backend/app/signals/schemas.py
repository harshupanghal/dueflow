"""Typed requests and responses of the stock and capacity routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HoursBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    centre: str = Field(max_length=200)  # the service allows 60
    hoursPerDay: str | None = Field(default=None, max_length=40)  # noqa: N815 - null takes it back
    daysPerWeek: int = Field(default=6, ge=1, le=7)  # noqa: N815 - counted from Monday


class ImportView(BaseModel):
    asOf: str  # noqa: N815
    ageDays: int  # noqa: N815
    fileName: str  # noqa: N815
    rowCount: int  # noqa: N815


class SignalOrder(BaseModel):
    salesOrderId: str  # noqa: N815
    reference: str
    buyerName: str  # noqa: N815
    dueOn: str | None  # noqa: N815


class ItemOrder(SignalOrder):
    needed: str
    coming: str
    short: str
    status: Literal["ready", "coming", "short"]


class NotLinkedOrder(BaseModel):
    purchaseId: str  # noqa: N815
    reference: str
    vendorName: str  # noqa: N815
    quantity: str  # what it still owes


class NeededItem(BaseModel):
    item: str
    description: str | None
    unit: str | None
    counted: str | None  # null when the stock count does not name the item
    setAside: str | None  # noqa: N815 - kept by orders whose material is already ready
    needed: str
    inHand: str  # noqa: N815 - what these orders can take from the count and later deliveries
    coming: str
    short: str
    shared: bool  # no count names it, so these orders may be counting the same stock
    orders: list[ItemOrder]  # the earliest promise first, as the stock is shared
    notLinked: list[NotLinkedOrder]  # noqa: N815 - only for a short item


class CentreOrder(SignalOrder):
    hours: str  # this order's own work
    promisedHours: str  # noqa: N815 - all work promised by its date
    availableHours: str | None  # noqa: N815 - null when nobody stated the centre's hours
    short: str | None


class WorkCentre(BaseModel):
    name: str
    hoursPerDay: str | None  # noqa: N815
    daysPerWeek: int | None  # noqa: N815
    undatedHours: str  # noqa: N815 - for orders without a promised date
    orders: list[CentreOrder]


class UnmatchedWork(BaseModel):
    fileRow: int  # noqa: N815
    order: str
    buyer: str | None
    centre: str
    hours: str
    problem: Literal["no-order", "several-orders"]


class Unknowns(BaseModel):
    noMaterialList: list[SignalOrder]  # noqa: N815
    noWork: list[SignalOrder]  # noqa: N815 - not named in the work list
    unmatchedWork: list[UnmatchedWork]  # noqa: N815


class SignalsView(BaseModel):
    today: str
    stock: ImportView | None
    work: ImportView | None
    materials: list[NeededItem]
    centres: list[WorkCentre]
    unknowns: Unknowns
