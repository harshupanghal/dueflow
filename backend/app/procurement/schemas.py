"""Typed responses of the procurement routes (contract field names)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.gst.schemas import GstNumber


class PurchaseSummary(BaseModel):
    purchaseId: str  # noqa: N815 - contract field name
    title: str
    createdAt: str  # noqa: N815
    quotationCount: int  # noqa: N815
    orderCount: int  # noqa: N815


class PurchaseList(BaseModel):
    items: list[PurchaseSummary]


class DeliveryCounts(BaseModel):
    """Orders by delivery outcome: counts only, never a score."""

    model_config = ConfigDict(populate_by_name=True)
    on_time: int = Field(alias="on-time")
    late: int
    overdue: int
    due: int
    no_date: int = Field(alias="no-date")


class VendorItem(BaseModel):
    vendorId: str  # noqa: N815
    name: str
    gst: GstNumber | None
    quotationCount: int  # noqa: N815
    orderCount: int  # noqa: N815
    deliveries: DeliveryCounts


class VendorList(BaseModel):
    items: list[VendorItem]


class QuotationView(BaseModel):
    quotationId: str  # noqa: N815
    vendorId: str  # noqa: N815
    vendorName: str  # noqa: N815
    reference: str
    quotedOn: str  # noqa: N815
    validUntil: str | None  # noqa: N815
    deliveryDays: int | None  # noqa: N815
    fileName: str  # noqa: N815
    goods: str
    tax: str | None  # null when a line does not state its rate
    freight: str | None  # null when not stated, which is not zero
    total: str | None  # null while tax or freight is unknown
    unknowns: list[Literal["tax", "freight"]]
    missingItems: int  # noqa: N815
    expired: bool
    lowest: bool  # lowest total among valid, like-for-like, fully stated quotations


class QuotedPrice(BaseModel):
    quotationId: str  # noqa: N815
    quantity: str
    unit: str | None
    unitPrice: str  # noqa: N815
    taxRate: str | None  # noqa: N815
    total: str
    lowest: bool
    fileRow: int  # noqa: N815
    source: str  # the file row as uploaded


class ComparedItem(BaseModel):
    item: str
    description: str | None
    issues: list[Literal["not-quoted-by-all", "unit-differs", "quantity-differs"]]
    prices: list[QuotedPrice]


class OrderFinding(BaseModel):
    kind: Literal[
        "quote-expired", "unit-differs", "price-higher", "price-lower",
        "quantity-differs", "tax-differs", "not-quoted", "not-ordered",
    ]  # fmt: skip
    item: str | None
    quoted: str | None
    ordered: str | None
    costDifference: str | None  # noqa: N815 - before tax, at the ordered quantity
    quoteRow: int | None  # noqa: N815
    orderRow: int | None  # noqa: N815


class ReceiptLine(BaseModel):
    item: str
    quantity: str


class ReceiptView(BaseModel):
    receiptId: str  # noqa: N815
    receivedOn: str  # noqa: N815
    reference: str | None
    lines: list[ReceiptLine]


class DeliveredItem(BaseModel):
    item: str
    unit: str | None
    ordered: str
    received: str
    outstanding: str  # negative when more came than was ordered


class DeliveryView(BaseModel):
    status: Literal["waiting", "part-received", "received"]
    timing: Literal["on-time", "late", "overdue", "due", "no-date"]
    expectedOn: str | None  # noqa: N815 - order date plus the days quoted
    completedOn: str | None  # noqa: N815
    daysLate: int | None  # noqa: N815 - negative when early
    items: list[DeliveredItem]
    receipts: list[ReceiptView]


class OrderView(BaseModel):
    orderId: str  # noqa: N815
    quotationId: str  # noqa: N815
    reference: str
    orderedOn: str  # noqa: N815
    fileName: str  # noqa: N815
    lineCount: int  # noqa: N815
    findings: list[OrderFinding]  # empty: the order matches the quotation exactly
    delivery: DeliveryView


class PurchaseView(BaseModel):
    purchaseId: str  # noqa: N815
    title: str
    createdAt: str  # noqa: N815
    today: str
    quotations: list[QuotationView]
    items: list[ComparedItem]
    orders: list[OrderView]


class VendorOrder(BaseModel):
    orderId: str  # noqa: N815
    purchaseId: str  # noqa: N815
    purchaseTitle: str  # noqa: N815
    reference: str
    orderedOn: str  # noqa: N815
    status: Literal["waiting", "part-received", "received"]
    timing: Literal["on-time", "late", "overdue", "due", "no-date"]
    expectedOn: str | None  # noqa: N815
    completedOn: str | None  # noqa: N815
    daysLate: int | None  # noqa: N815
    differences: int  # from the quotation it was placed on


class VendorPrice(BaseModel):
    quotationId: str  # noqa: N815
    purchaseId: str  # noqa: N815
    reference: str
    quotedOn: str  # noqa: N815
    quantity: str
    unit: str | None
    unitPrice: str  # noqa: N815
    change: str | None  # against the previous quotation in the same unit
    changePercent: str | None  # noqa: N815


class VendorPriceHistory(BaseModel):
    item: str
    prices: list[VendorPrice]  # newest first


class VendorView(VendorItem):
    orders: list[VendorOrder]
    items: list[VendorPriceHistory]


class DraftLine(BaseModel):
    page: int
    text: str  # the document's own words, which the values beside it were read from
    item: str
    description: str
    unit: str
    quantity: str  # plain digits; blank when it could not be read
    unitPrice: str  # noqa: N815
    taxRate: str  # noqa: N815
    check: str | None  # what to look at, in words


class UnreadLine(BaseModel):
    page: int
    text: str


class LineDraft(BaseModel):
    """Lines read from a PDF or scan, for a person to check. Nothing of it is saved."""

    fileName: str  # noqa: N815
    pageCount: int  # noqa: N815
    scannedPages: list[int]  # noqa: N815 - read from a picture, where digits can be misread
    emptyPages: list[int]  # noqa: N815 - pages where no line was found
    goods: str | None  # what the lines come to as read; null when one is incomplete
    lines: list[DraftLine]
    notRead: list[UnreadLine]  # noqa: N815 - lines inside the table that are not items
