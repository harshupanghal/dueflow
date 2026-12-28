"""Add-only registration point for API routers (shared file; later Units append a line).

Each component exposes ``router``; ``all_routers()`` returns them in a fixed order.
"""

from __future__ import annotations

from fastapi import APIRouter


def all_routers() -> list[APIRouter]:
    from app.identity.router import router as identity_router

    routers: list[APIRouter] = []
    # REGISTER-ROUTERS-BELOW (add-only)
    routers.append(identity_router)
    from app.identity.google_router import router as google_router

    routers.append(google_router)
    from app.case.router import router as case_router

    routers.append(case_router)
    from app.documents.router import router as documents_router

    routers.append(documents_router)
    from app.documents.email_router import router as email_router

    routers.append(email_router)
    from app.platform.jobs_router import router as jobs_router

    routers.append(jobs_router)
    from app.extraction.router import router as extraction_router

    routers.append(extraction_router)
    from app.values.router import router as values_router

    routers.append(values_router)
    from app.rules.router import router as rules_router

    routers.append(rules_router)
    from app.rules.resolution_router import router as resolution_router

    routers.append(resolution_router)
    from app.approval.router import router as approval_router

    routers.append(approval_router)
    from app.extraction.reply_router import router as reply_router

    routers.append(reply_router)
    from app.identity.audit_router import router as audit_router

    routers.append(audit_router)
    from app.lifecycle.router import router as lifecycle_router

    routers.append(lifecycle_router)
    from app.identity.members_router import router as members_router
    from app.identity.profile_router import router as profile_router
    from app.identity.workspaces_router import router as workspaces_router

    routers.append(members_router)
    routers.append(workspaces_router)
    routers.append(profile_router)
    from app.payments.router import router as payments_router

    routers.append(payments_router)
    from app.procurement.router import router as procurement_router

    routers.append(procurement_router)
    from app.fulfilment.router import router as fulfilment_router

    routers.append(fulfilment_router)
    from app.signals.router import router as signals_router

    routers.append(signals_router)
    from app.compliance.router import router as compliance_router

    routers.append(compliance_router)
    from app.insights.router import router as insights_router

    routers.append(insights_router)
    from app.knowledge.router import router as knowledge_router

    routers.append(knowledge_router)
    from app.sources.router import router as sources_router

    routers.append(sources_router)
    from app.ask.router import router as ask_router

    routers.append(ask_router)
    from app.connections.router import router as connections_router
    from app.einvoice.router import router as einvoice_router
    from app.gst.router import router as gst_router
    from app.imports.receipts_router import router as outside_receipts_router
    from app.imports.tally_router import router as tally_router
    from app.imports.zoho_router import router as zoho_router
    from app.mailbox.router import router as mailbox_router

    routers.append(connections_router)
    routers.append(zoho_router)
    routers.append(gst_router)
    routers.append(tally_router)
    routers.append(mailbox_router)
    routers.append(einvoice_router)
    routers.append(outside_receipts_router)
    return routers
