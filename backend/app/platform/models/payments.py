"""ORM tables: payment intelligence (bank-statement ingestion and reconciliation).

A statement reconciles against many cases at once and is not itself a case action, so these
tables are workspace-scoped, not case-scoped, and separate from ``Case``/``Document``/
``CaseException`` (see the decision note in the implementation plan).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType, _in


class PaymentStatement(Base):
    __tablename__ = "payment_statement"
    statement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    original_name: Mapped[str] = mapped_column(String(255))
    content_hash: Mapped[str] = mapped_column(String(64))
    row_count: Mapped[int] = mapped_column(Integer)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("workspace_id", "content_hash", name="uq_statement_workspace_hash"),
        CheckConstraint("row_count >= 1", name="ck_statement_row_count"),
        Index("ix_statement_workspace_uploaded", "workspace_id", "uploaded_at"),
    )


class BankTransaction(Base):
    __tablename__ = "bank_transaction"
    transaction_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    statement_id: Mapped[str] = mapped_column(ForeignKey("payment_statement.statement_id"))
    line_ref: Mapped[str] = mapped_column(String(10))
    txn_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    direction: Mapped[str] = mapped_column(String(6))
    reference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    raw_row: Mapped[str] = mapped_column(String(500))
    # The same receipt read twice from a connected account stays one receipt.
    external_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    __table_args__ = (
        UniqueConstraint("workspace_id", "external_id", name="uq_transaction_external_id"),
        UniqueConstraint("statement_id", "line_ref", name="uq_transaction_statement_line"),
        CheckConstraint(_in("direction", ("credit", "debit")), name="ck_transaction_direction"),
        CheckConstraint("amount > 0", name="ck_transaction_amount"),
        Index("ix_transaction_workspace_statement", "workspace_id", "statement_id"),
    )


class PaymentMatch(Base):
    __tablename__ = "payment_match"
    match_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    transaction_id: Mapped[str] = mapped_column(
        ForeignKey("bank_transaction.transaction_id"), unique=True
    )
    case_id: Mapped[str | None] = mapped_column(ForeignKey("case.case_id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    compared_values: Mapped[dict[str, str]] = mapped_column(JsonType)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            _in("status", ("matched", "amount-mismatch", "unmatched", "ambiguous", "split")),
            name="ck_match_status",
        ),
        CheckConstraint(
            "(status in ('matched', 'amount-mismatch')) = (case_id is not null)",
            name="ck_match_case_iff_resolved",
        ),
        Index("ix_match_workspace_case", "workspace_id", "case_id"),
    )


class CaseAdjustment(Base):
    """A credit note, TDS or buyer deduction a person recorded: reduces what the case is owed."""

    __tablename__ = "case_adjustment"
    adjustment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    kind: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    adjusted_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        CheckConstraint(
            _in("kind", ("credit-note", "tds", "buyer-deduction")), name="ck_adjustment_kind"
        ),
        CheckConstraint("amount > 0", name="ck_adjustment_amount"),
        CheckConstraint(
            "(removed_at is null) = (removed_by is null)", name="ck_adjustment_removed_by_person"
        ),
        Index("ix_adjustment_workspace_case", "workspace_id", "case_id"),
    )


class PaymentAllocation(Base):
    """The part of one bank receipt a person gave to one case (its match has status ``split``)."""

    __tablename__ = "payment_allocation"
    allocation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    transaction_id: Mapped[str] = mapped_column(ForeignKey("bank_transaction.transaction_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    __table_args__ = (
        UniqueConstraint("transaction_id", "case_id", name="uq_allocation_transaction_case"),
        CheckConstraint("amount > 0", name="ck_allocation_amount"),
        Index("ix_allocation_workspace_case", "workspace_id", "case_id"),
    )
