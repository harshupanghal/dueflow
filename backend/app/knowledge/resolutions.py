"""Past resolutions: exceptions a person resolved, as sources that can be searched."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.platform.context import WorkspaceContext
from app.platform.models import Buyer, Case, CaseException

_OUTCOMES = {
    "buyer-accepted": "buyer accepted",
    "invoice-corrected": "invoice corrected",
    "not-an-issue": "not an issue",
}


@dataclass(frozen=True)
class Resolution:
    exception: CaseException
    case: Case
    buyer_name: str

    @property
    def said(self) -> str:
        """What was wrong and what the person wrote about it."""
        return f"{self.exception.issue}\n{self.exception.resolution_note or ''}"

    @property
    def about(self) -> str:
        """What it is known by: how it ended, the buyer and the case's numbers."""
        outcome = _OUTCOMES.get(self.exception.resolution_outcome or "", "")
        numbers = (
            f"{self.case.case_number} {self.case.po_reference} {self.case.invoice_number or ''}"
        )
        return f"{self.exception.category} {outcome} {self.buyer_name} {numbers}"


def past_resolutions(session: Session, ctx: WorkspaceContext) -> list[Resolution]:
    """Newest first. A later check run lists a difference again, so the same answer counts once."""
    rows = session.execute(
        select(CaseException, Case, Buyer.name)
        .join(Case, Case.case_id == CaseException.case_id)
        .join(Buyer, Buyer.buyer_id == Case.buyer_id)
        .where(
            CaseException.workspace_id == ctx.workspace_id,
            Case.workspace_id == ctx.workspace_id,
            Case.deletion_status == "none",
            CaseException.status == "resolved",
        )
        .order_by(CaseException.resolved_at.desc(), CaseException.exception_id)
    ).all()
    found: dict[tuple[str, str, str | None, str | None], Resolution] = {}
    for exc, case, buyer_name in rows:
        same = (case.case_id, exc.issue, exc.resolution_outcome, exc.resolution_note)
        found.setdefault(same, Resolution(exc, case, buyer_name))
    return list(found.values())
