"""Generalize CaseException: category, severity, uncertainty, status, resolution and a real owner.

Replaces the hardcoded ``likely_owner`` placeholder with values derived from the rule and its
result (``exceptions.wording.classify``), the same deterministic, versioned-with-the-rule-set
pattern already used for ``issue``/``next_step``. ``status``/``resolution_outcome`` are new,
mutable lifecycle fields (BR6 generalization, audit 2026-12-19).

Backfill note: existing rows get a correct ``category``/``severity``/``uncertainty``/``likely_owner``
from their rule and outcome, but keep ``status='open'``/``resolution_outcome=null`` regardless of
whether they were already cited in a sent message - reconstructing that retroactively would need a
join across draft/approval/send-attempt history that is out of scope for this change. Only sends
from this point on set status/resolution_outcome (``exceptions.service.mark_addressed``).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

_BACKFILL = """
update case_exception ce
set
  category = case
    when cr.rule_id = 'PO_INVOICE_REFERENCE' then 'reference-mismatch'
    when cr.rule_id = 'DATE_PO_VALIDITY' then 'date-issue'
    when cr.rule_id in ('PO_INVOICE_UNIT_PRICE', 'PO_INVOICE_LINE_TOTAL', 'PO_INVOICE_TOTAL')
      then 'amount-mismatch'
    when cr.rule_id in ('INVOICE_LINE_ARITHMETIC', 'INVOICE_TOTAL_ARITHMETIC')
      then 'arithmetic-error'
    when cr.rule_id = 'REVIEW_PARTIAL_PAYMENT' then 'payment-discrepancy'
    else 'quantity-mismatch'
  end,
  severity = case
    when cr.rule_id in ('DATE_PO_VALIDITY', 'REVIEW_PARTIAL_DELIVERY', 'REVIEW_PARTIAL_PAYMENT')
      then 'medium'
    when ce.compared_values ? 'emailQuantity' then 'medium'
    else 'high'
  end,
  uncertainty = case
    when cr.outcome = 'cannot-determine' then 'cannot-determine'
    when jsonb_array_length(ce.unknowns) > 0 then 'incomplete-evidence'
    else 'confirmed'
  end,
  likely_owner = case
    when cr.rule_id in ('INVOICE_LINE_ARITHMETIC', 'INVOICE_TOTAL_ARITHMETIC')
      then 'Your own accounts team (correct and reissue the invoice)'
    when cr.rule_id in ('INVOICE_DELIVERY_QUANTITY', 'INVOICE_RECEIPT_QUANTITY',
                         'REVIEW_PARTIAL_DELIVERY')
      then 'Buyer''s receiving / warehouse team'
    when cr.rule_id = 'REVIEW_PARTIAL_PAYMENT' then 'Buyer''s AP / finance team'
    when cr.rule_id = 'DATE_PO_VALIDITY' then 'Buyer''s procurement team'
    else 'Buyer''s AP / procurement team'
  end
from check_result cr
where cr.check_result_id = ce.check_result_id
"""


def upgrade() -> None:
    op.add_column("case_exception", sa.Column("category", sa.String(length=40), nullable=True))
    op.add_column("case_exception", sa.Column("severity", sa.String(length=10), nullable=True))
    op.add_column("case_exception", sa.Column("uncertainty", sa.String(length=30), nullable=True))
    op.add_column(
        "case_exception",
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
    )
    op.add_column(
        "case_exception", sa.Column("resolution_outcome", sa.String(length=40), nullable=True)
    )
    op.execute(sa.text(_BACKFILL))
    op.alter_column("case_exception", "category", nullable=False)
    op.alter_column("case_exception", "severity", nullable=False)
    op.alter_column("case_exception", "uncertainty", nullable=False)
    op.create_check_constraint(
        "ck_exception_severity", "case_exception", "severity in ('high', 'medium', 'low')"
    )
    op.create_check_constraint(
        "ck_exception_uncertainty",
        "case_exception",
        "uncertainty in ('confirmed', 'incomplete-evidence', 'cannot-determine')",
    )
    op.create_check_constraint(
        "ck_exception_status", "case_exception", "status in ('open', 'addressed')"
    )
    op.create_check_constraint(
        "ck_exception_resolution",
        "case_exception",
        "resolution_outcome is null or resolution_outcome in ('follow-up-sent')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_exception_resolution", "case_exception", type_="check")
    op.drop_constraint("ck_exception_status", "case_exception", type_="check")
    op.drop_constraint("ck_exception_uncertainty", "case_exception", type_="check")
    op.drop_constraint("ck_exception_severity", "case_exception", type_="check")
    op.drop_column("case_exception", "resolution_outcome")
    op.drop_column("case_exception", "status")
    op.drop_column("case_exception", "uncertainty")
    op.drop_column("case_exception", "severity")
    op.drop_column("case_exception", "category")
