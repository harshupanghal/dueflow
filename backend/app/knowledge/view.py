"""The library as a person may see it, and the answer to a search with every source quoted."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.knowledge.library import in_force, visible
from app.knowledge.ranking import Source, best, nowhere
from app.knowledge.resolutions import Resolution, past_resolutions
from app.knowledge.words import question_terms, segments, terms
from app.platform.authz import is_allowed
from app.platform.context import WorkspaceContext
from app.platform.db import scoped
from app.platform.errors import validation_failed
from app.platform.models import AppUser, CompanyDocument, DocumentPassage
from app.rules.dates import india_today


def _day(moment: datetime | None) -> str | None:
    return india_today(moment).isoformat() if moment else None


def library_view(session: Session, ctx: WorkspaceContext) -> dict[str, Any]:
    """Waiting for approval first, then those in force, then the replaced ones; by title."""
    rows = (
        session.execute(
            select(CompanyDocument)
            .where(visible(ctx))
            .order_by(func.lower(CompanyDocument.title), CompanyDocument.added_at)
        )
        .scalars()
        .all()
    )
    people = {u.user_id: u.email for u in scoped(session, ctx, AppUser, "user_id").list()}
    current = {r.title.lower() for r in rows if r.approved_at and not r.replaced_at}
    items = []
    for row in rows:
        state = "replaced" if row.replaced_at else "approved" if row.approved_at else "waiting"
        items.append(
            {
                "documentId": row.document_id,
                "title": row.title,
                "kind": row.kind,
                "audience": row.audience,
                "fileName": row.original_name,
                "pageCount": row.page_count,
                "unreadPages": row.unread_pages,
                "state": state,
                "addedOn": _day(row.added_at),
                "addedBy": people.get(row.added_by),
                "approvedOn": _day(row.approved_at),
                "approvedBy": people.get(row.approved_by or ""),
                "replacesCurrent": state == "waiting" and row.title.lower() in current,
            }
        )
    order = ("waiting", "approved", "replaced")
    items.sort(key=lambda i: order.index(str(i["state"])))
    actions = ["add", *(["approve", "remove"] if is_allowed(ctx, "manage-knowledge") else [])]
    return {
        "documents": items,
        "allowedActions": actions,
        "audiences": ["everyone", *(["owners"] if ctx.is_owner else [])],
    }


def _quoted(text: str, wanted: Collection[str]) -> list[dict[str, Any]]:
    return [{"text": s.text, "found": s.found} for s in segments(text, wanted)]


def _passage_sources(
    session: Session, asked: Collection[str], documents: dict[str, CompanyDocument]
) -> list[Source]:
    """Passages with any word asked for, and all of a document whose title has one."""
    titles = {i: terms(f"{d.title} {d.kind}") for i, d in documents.items()}
    named = [i for i, title in titles.items() if title & set(asked)]
    rows = session.execute(
        select(DocumentPassage.passage_id, DocumentPassage.document_id, DocumentPassage.terms)
        .where(
            DocumentPassage.document_id.in_(documents),
            or_(
                DocumentPassage.terms.overlap(list(asked)),
                DocumentPassage.document_id.in_(named),
            ),
        )
        .join(CompanyDocument, CompanyDocument.document_id == DocumentPassage.document_id)
        .order_by(func.lower(CompanyDocument.title), DocumentPassage.page, DocumentPassage.position)
    ).all()
    return [Source(p, d, frozenset(found), titles[d]) for p, d, found in rows]


def _passages(
    session: Session,
    shown: list[str],
    asked: Collection[str],
    documents: dict[str, CompanyDocument],
) -> list[dict[str, Any]]:
    rows = session.execute(
        select(DocumentPassage).where(DocumentPassage.passage_id.in_(shown))
    ).scalars()
    by_id = {p.passage_id: p for p in rows}
    return [
        {
            "documentId": p.document_id,
            "title": documents[p.document_id].title,
            "kind": documents[p.document_id].kind,
            "page": p.page,
            "pageCount": documents[p.document_id].page_count,
            "approvedOn": _day(documents[p.document_id].approved_at),
            "quote": _quoted(p.text, asked),
        }
        for p in (by_id[i] for i in shown)
    ]


def _resolution(found: Resolution, asked: Collection[str]) -> dict[str, Any]:
    exc = found.exception
    return {
        "caseId": found.case.case_id,
        "caseNumber": found.case.case_number,
        "buyerName": found.buyer_name,
        "invoiceNumber": found.case.invoice_number,
        "issue": _quoted(exc.issue, asked),
        "outcome": exc.resolution_outcome,
        "note": _quoted(exc.resolution_note or "", asked),
        "resolvedOn": _day(exc.resolved_at),
    }


def search_view(session: Session, ctx: WorkspaceContext, question: str) -> dict[str, Any]:
    asked = question_terms(question)
    if not asked:
        raise validation_failed("question", "Type a few words of what you are looking for.")
    documents = {
        d.document_id: d
        for d in session.execute(select(CompanyDocument).where(visible(ctx), in_force())).scalars()
    }
    in_documents = _passage_sources(session, asked, documents)
    past = {r.exception.exception_id: r for r in past_resolutions(session, ctx)}
    in_cases = [Source(i, r.case.case_id, terms(r.said), terms(r.about)) for i, r in past.items()]
    missing = nowhere([*in_documents, *in_cases], asked.keys())
    unread = Counter({i: len(d.unread_pages) for i, d in documents.items()})
    return {
        "documents": _passages(session, best(in_documents, asked.keys()), asked, documents),
        "resolutions": [_resolution(past[i], asked) for i in best(in_cases, asked.keys())],
        "notFound": [typed for term, typed in asked.items() if term in missing],
        "searched": {
            "documents": len(documents),
            "unreadPages": unread.total(),
            "resolutions": len(past),
        },
    }
