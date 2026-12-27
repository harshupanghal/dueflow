"""Month by month: money invoiced and received, and what was due from suppliers and to customers."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.insights.history import invoice_facts, load_history, pattern_events
from app.insights.periods import by_month
from app.payments.balances import linked_receipts
from app.platform.context import WorkspaceContext
from app.rules.money import money_text


def trends_view(session: Session, ctx: WorkspaceContext, *, today: date) -> dict[str, Any]:
    history = load_history(session, ctx, today)
    invoices = invoice_facts(history)
    events = pattern_events(history, today)
    months = by_month(
        today,
        invoiced=[(i.invoice_date, i.total) for i in invoices if i.invoice_date and i.total],
        received=linked_receipts(session, ctx),
        supplier=[(e.on, e.happened) for e in events if e.on and e.kind == "supplier-late"],
        dispatch=[(e.on, e.happened) for e in events if e.on and e.kind == "sent-late"],
    )
    return {
        "today": today.isoformat(),
        "undatedInvoices": sum(i.invoice_date is None or i.total is None for i in invoices),
        "months": [
            {
                "month": m.first.isoformat()[:7],
                "invoiced": money_text(m.invoiced),
                "invoices": m.invoices,
                "received": money_text(m.received),
                "supplierDue": m.supplier_due,
                "supplierLate": m.supplier_late,
                "dispatchDue": m.dispatch_due,
                "dispatchLate": m.dispatch_late,
            }
            for m in months
        ],
    }
