"""Allow the full rule set in check_result.rule_id (FR8)."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_RULES = (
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
)


def _replace(condition: str) -> None:
    op.drop_constraint("ck_result_rule", "check_result", type_="check")
    op.create_check_constraint("ck_result_rule", "check_result", condition)


def upgrade() -> None:
    op.execute(
        "insert into rule_set (rule_set_version, released_at, description) values "
        "('full-1', '2026-12-10', 'PO, invoice, arithmetic, date, delivery and receipt checks')"
    )
    _replace("rule_id in (" + ", ".join(f"'{rule}'" for rule in _RULES) + ")")


def downgrade() -> None:
    _replace("rule_id = 'PO_INVOICE_QUANTITY'")
    op.execute("delete from rule_set where rule_set_version = 'full-1'")
