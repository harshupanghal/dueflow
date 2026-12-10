"""Image and email-text documents, and the part-payment review rule (FR4.2, FR4.3, FR8.6)."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_OLD_RULES = (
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


def _replace(table: str, name: str, condition: str) -> None:
    op.drop_constraint(name, table, type_="check")
    op.create_check_constraint(name, table, condition)


def _rules(rules: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{rule}'" for rule in rules)
    _replace("check_result", "ck_result_rule", f"rule_id in ({listed})")


def upgrade() -> None:
    op.execute(
        "insert into rule_set (rule_set_version, released_at, description) values "
        "('full-2', '2026-12-10', 'full-1 plus buyer email claims')"
    )
    _rules((*_OLD_RULES, "REVIEW_PARTIAL_PAYMENT"))
    _replace(
        "document",
        "ck_document_mime",
        "mime_type in ('application/pdf', 'image/png', 'image/jpeg', 'text/plain')",
    )


def downgrade() -> None:
    # Fails, and changes nothing, while rows of the new kinds exist.
    _replace("document", "ck_document_mime", "mime_type = 'application/pdf'")
    _rules(_OLD_RULES)
    op.execute("delete from rule_set where rule_set_version = 'full-2'")
