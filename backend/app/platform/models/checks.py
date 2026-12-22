"""ORM tables: checks."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.models.base import Base, JsonType, _in


class RuleSet(Base):
    __tablename__ = "rule_set"
    rule_set_version: Mapped[str] = mapped_column(String(40), primary_key=True)
    released_at: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(200))


class CheckRun(Base):
    __tablename__ = "check_run"
    check_run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    rule_set_version: Mapped[str] = mapped_column(ForeignKey("rule_set.rule_set_version"))
    case_content_version: Mapped[int] = mapped_column(Integer)
    inputs_hash: Mapped[str] = mapped_column(String(64))
    ran_by: Mapped[str] = mapped_column(ForeignKey("app_user.user_id"))
    ran_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("case_content_version >= 0", name="ck_check_cv"),
        Index("ix_check_workspace_case", "workspace_id", "case_id", "ran_at"),
    )


RULE_IDS = (
    "PO_INVOICE_REFERENCE",
    "DATE_PO_VALIDITY",
    "PO_INVOICE_QUANTITY",
    "PO_INVOICE_UNIT_PRICE",
    "PO_INVOICE_LINE_TOTAL",
    "PO_INVOICE_TOTAL",
    "INVOICE_LINE_ARITHMETIC",
    "INVOICE_TOTAL_ARITHMETIC",
    "INVOICE_DELIVERY_QUANTITY",
    "INVOICE_RECEIPT_QUANTITY",
    "REVIEW_PARTIAL_DELIVERY",
    "REVIEW_PARTIAL_PAYMENT",
)


class CheckResult(Base):
    __tablename__ = "check_result"
    check_result_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    check_run_id: Mapped[str] = mapped_column(ForeignKey("check_run.check_run_id"))
    rule_id: Mapped[str] = mapped_column(String(40))
    line_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    outcome: Mapped[str] = mapped_column(String(20))
    compared_values: Mapped[dict[str, str]] = mapped_column(JsonType)
    missing_items: Mapped[list[str]] = mapped_column(JsonType)
    __table_args__ = (
        CheckConstraint(_in("rule_id", RULE_IDS), name="ck_result_rule"),
        CheckConstraint(
            _in("outcome", ("pass", "fail", "review", "cannot-determine")), name="ck_result_outcome"
        ),
        Index("ix_result_run", "check_run_id"),
    )


RESOLUTION_OUTCOMES = ("follow-up-sent", "buyer-accepted", "invoice-corrected", "not-an-issue")
# The outcomes a person may record when resolving an exception (rules.exception_resolution).
PERSON_OUTCOMES = ("buyer-accepted", "invoice-corrected", "not-an-issue")


class CaseException(Base):
    __tablename__ = "case_exception"
    exception_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspace.workspace_id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("case.case_id"))
    check_result_id: Mapped[str] = mapped_column(
        ForeignKey("check_result.check_result_id"), unique=True
    )
    issue: Mapped[str] = mapped_column(String(200))
    compared_values: Mapped[dict[str, str]] = mapped_column(JsonType)
    unknowns: Mapped[list[str]] = mapped_column(JsonType)
    not_verified: Mapped[list[str]] = mapped_column(JsonType)
    likely_owner: Mapped[str] = mapped_column(String(80))
    next_step: Mapped[str] = mapped_column(String(200))
    # Classification set once at creation, from the rule and its result (wording.classify):
    category: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(10))
    uncertainty: Mapped[str] = mapped_column(String(30))
    # Lifecycle, updated after creation: open -> addressed when a follow-up citing it is sent
    # (exceptions.service.mark_addressed); open or addressed -> resolved, and back to open, by a
    # person (rules.exception_resolution).
    status: Mapped[str] = mapped_column(String(20), default="open")
    resolution_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(ForeignKey("app_user.user_id"), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(_in("severity", ("high", "medium", "low")), name="ck_exception_severity"),
        CheckConstraint(
            _in("uncertainty", ("confirmed", "incomplete-evidence", "cannot-determine")),
            name="ck_exception_uncertainty",
        ),
        CheckConstraint(
            _in("status", ("open", "addressed", "resolved")), name="ck_exception_status"
        ),
        CheckConstraint(
            "(status = 'resolved') = (resolved_at is not null and resolved_by is not null)",
            name="ck_exception_resolved_by_person",
        ),
        CheckConstraint(
            f"resolution_outcome is null or {_in('resolution_outcome', RESOLUTION_OUTCOMES)}",
            name="ck_exception_resolution",
        ),
        Index("ix_exception_workspace_case", "workspace_id", "case_id"),
    )


class ExplanationStatement(Base):
    __tablename__ = "explanation_statement"
    statement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    exception_id: Mapped[str] = mapped_column(ForeignKey("case_exception.exception_id"))
    text: Mapped[str] = mapped_column(String(400))
    source_refs: Mapped[list[dict[str, Any]]] = mapped_column(JsonType)
    __table_args__ = (
        CheckConstraint("jsonb_array_length(source_refs) >= 1", name="ck_statement_has_source"),
        Index("ix_statement_exception", "exception_id"),
    )
