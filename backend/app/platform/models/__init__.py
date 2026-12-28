"""SQLAlchemy models for every U1 table (entities.md) plus ``rate_counter`` (SD-4).

Enumerations are stored as text with check constraints so migrations stay simple. Every tenant-owned
table carries ``workspace_id`` and every tenant index leads with it.
"""

from app.platform.models.approval import ApprovalRequest, Draft, SendAttempt
from app.platform.models.base import CASE_STATES, Base, JsonType
from app.platform.models.cases import Buyer, BuyerContact, Case, Document, Job, TimelineEvent
from app.platform.models.checks import (
    RULE_IDS,
    CaseException,
    CheckResult,
    CheckRun,
    ExplanationStatement,
    RuleSet,
)
from app.platform.models.compliance import CaseDocumentChoice, RecordCopy, RequiredRecord
from app.platform.models.connections import Connection, TallyDelivery
from app.platform.models.data_sources import DataSource
from app.platform.models.extraction import (
    ConfirmedValue,
    ExtractedValue,
    ExtractionRun,
    ValueChange,
)
from app.platform.models.fulfilment import (
    MaterialLine,
    MaterialList,
    OrderDispatch,
    OrderDispatchLine,
    OrderMilestone,
    OrderSupply,
    SalesOrder,
    SalesOrderLine,
)
from app.platform.models.identity import (
    AppUser,
    AuditEntry,
    RateCounter,
    Session,
    VerificationToken,
    Workspace,
)
from app.platform.models.inventory import StockList, StockRow, WorkCentre, WorkList, WorkRow
from app.platform.models.knowledge import CompanyDocument, DocumentPassage
from app.platform.models.payments import (
    BankTransaction,
    CaseAdjustment,
    PaymentAllocation,
    PaymentMatch,
    PaymentStatement,
)
from app.platform.models.procurement import (
    OrderReceipt,
    OrderReceiptLine,
    ProcurementLine,
    Purchase,
    PurchaseOrder,
    Quotation,
    Vendor,
)

__all__ = [
    "CASE_STATES",
    "Base",
    "JsonType",
    "Workspace",
    "AppUser",
    "VerificationToken",
    "Session",
    "RateCounter",
    "AuditEntry",
    "Buyer",
    "BuyerContact",
    "Case",
    "TimelineEvent",
    "Document",
    "Job",
    "ExtractionRun",
    "ExtractedValue",
    "ConfirmedValue",
    "ValueChange",
    "RuleSet",
    "CheckRun",
    "RULE_IDS",
    "CheckResult",
    "CaseException",
    "ExplanationStatement",
    "Draft",
    "ApprovalRequest",
    "SendAttempt",
    "PaymentStatement",
    "BankTransaction",
    "PaymentMatch",
    "CaseAdjustment",
    "PaymentAllocation",
    "TallyDelivery",
    "Vendor",
    "Purchase",
    "Quotation",
    "PurchaseOrder",
    "ProcurementLine",
    "OrderReceipt",
    "OrderReceiptLine",
    "MaterialLine",
    "MaterialList",
    "OrderDispatch",
    "OrderDispatchLine",
    "OrderMilestone",
    "OrderSupply",
    "SalesOrder",
    "SalesOrderLine",
    "StockList",
    "StockRow",
    "WorkCentre",
    "WorkList",
    "WorkRow",
    "CaseDocumentChoice",
    "RecordCopy",
    "CompanyDocument",
    "DocumentPassage",
    "RequiredRecord",
    "DataSource",
    "Connection",
]
