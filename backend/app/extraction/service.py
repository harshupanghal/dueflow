"""Extraction: start the job, run it, store values with their source (BR3.1 to BR3.5, FR6.1, FR5.2).

The job reads each PO and invoice document, asks the provider once per document, validates every
answer, and only then stores everything in one transaction (invalid output stores nothing). A value
the provider could not read, or whose quoted text cannot be found on the cited page, is stored as
``unresolved`` with no value: the system never fills a gap with a guess.
"""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.recorder import record
from app.case import service as case_service
from app.documents.store import DocumentStore, StoredFile, StoreError
from app.extraction.provider import AiError, AiExtractor, AiGateProof, ExtractionOutput, RawValue
from app.platform import jobs
from app.platform.context import Clock, WorkspaceContext, new_id, system_context, utc_now
from app.platform.db import Database, scoped
from app.platform.errors import AppError, conflict, transition_refused
from app.platform.logging import log_event
from app.platform.models import (
    ConfirmedValue,
    Document,
    ExtractedValue,
    ExtractionRun,
    Job,
    Workspace,
)
from app.values import readiness
from app.worker import JobContext, JobFailure

READ_ROLES = ("po", "invoice")
FAILURE_REASONS = {
    "timeout": "provider_timeout",
    "unavailable": "provider_unavailable",
    "refused": "provider_refused",
    "invalid_output": "invalid_output",
    "ai_processing_off": "ai_processing_off",
}
_SPACE = re.compile(r"\s+")


_NUMBER_TOKEN = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text).strip().lower()


def _quote_states_value(key: str, raw_value: str, quote: str) -> bool:
    """True only if the quote states the value as a whole token (R-02, BR3.3).

    A quantity must equal one whole number in the quote: ``10`` is not found in "Quantity 100",
    ``5`` is not found in "2025" or "12.5". Thousands commas are read as part of the number. Any
    other value (a PO reference) must not touch a letter, digit or hyphen on either side.
    """
    if readiness.line_ref_of(key) is None:
        pattern = rf"(?<![0-9a-z\-]){re.escape(_norm(raw_value))}(?![0-9a-z\-])"
        return re.search(pattern, quote) is not None
    wanted = readiness.validate_value_text(key, raw_value)
    for token in _NUMBER_TOKEN.findall(quote):
        try:
            if readiness.validate_value_text(key, token.replace(",", "")) == wanted:
                return True
        except AppError:
            continue
    return False


def start_extraction(
    db: Database, ctx: WorkspaceContext, case_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    """POST /cases/{id}/extractions (BR3.1, BR3.2).

    Refuses unless the flag is on, both a PO and an invoice are present and the case is in
    ``documents-ready``. A job that is already queued or running is returned, not duplicated.
    """
    with db.begin() as session:
        case = case_service.get_case(session, ctx, case_id, for_update=True)
        workspace = session.get(Workspace, ctx.workspace_id)
        assert workspace is not None
        if not workspace.ai_processing_enabled:
            raise conflict("ai_processing_off", "AI processing is turned off for this workspace.")
        present = set(
            session.execute(
                select(Document.document_type).where(
                    Document.workspace_id == ctx.workspace_id,
                    Document.case_id == case_id,
                    Document.document_type.in_(READ_ROLES),
                )
            ).scalars()
        )
        missing = [role for role in READ_ROLES if role not in present]
        if missing:
            raise AppError(
                "conflict",
                "Upload both the PO and the invoice PDF first.",
                {"reason": "documents_missing", "missing": missing},
            )
        active = (
            session.execute(
                select(Job).where(
                    Job.workspace_id == ctx.workspace_id,
                    Job.case_id == case.case_id,
                    Job.status.in_(("queued", "running")),
                )
            )
            .scalars()
            .first()
        )
        if active is not None:
            return jobs.job_view(active)
        if case.state != "documents-ready":
            raise transition_refused("case_state", case.state)
        job = jobs.enqueue(session, ctx, case_id, now=now)
        record(session, ctx, "extraction-run", case_id=case_id, ref=("job", job.job_id), now=now)
        return jobs.job_view(job)


@dataclass(frozen=True)
class _Source:
    document_id: str
    document_type: str
    page_count: int
    stored: StoredFile


def _page_texts(data: bytes) -> list[str]:
    try:
        return [(page.extract_text() or "") for page in PdfReader(io.BytesIO(data)).pages]
    except Exception:  # noqa: BLE001 - an unreadable file is reported, its text is never shown
        raise JobFailure("document_unreadable") from None


def _key_for(role: str, provider_key: str) -> str | None:
    """Map the provider's key to the catalogue key for this document's role, or None if not allowed."""
    candidate = f"{role}.{provider_key}"
    if readiness.line_ref_of(candidate) is not None or candidate == f"{role}.poReference":
        return candidate
    return None


def _validate(
    role: str, output: ExtractionOutput, pages: list[str], page_count: int
) -> list[tuple[str, RawValue | None]]:
    """(field key, value or None) per accepted key; None means unresolved. Unknown keys are invalid output."""
    result: dict[str, RawValue | None] = {}
    for value in output.values:
        key = _key_for(role, value.field_key)
        if key is None or key in result:
            raise AiError("invalid_output")
        if (
            not 1 <= value.page <= page_count
            or not 1 <= len(value.quoted_text) <= 500
            or len(value.raw_value) > 60
        ):
            raise AiError("invalid_output")
        try:
            stored = readiness.validate_value_text(key, value.raw_value)
        except Exception:  # noqa: BLE001 - a value that fails the field rules is not stored as fact
            result[key] = None
            continue
        quote = _norm(value.quoted_text)
        # Traceable only if the quote is on the cited page AND the quote states the value as a whole token.
        traceable = quote in _norm(pages[value.page - 1]) and _quote_states_value(
            key, value.raw_value, quote
        )
        result[key] = (
            RawValue(key, stored, value.page, value.quoted_text, value.confidence)
            if traceable
            else None
        )
    for unresolved in output.unresolved:
        key = _key_for(role, unresolved)
        if key is None:
            raise AiError("invalid_output")
        result.setdefault(key, None)
    return list(result.items())


def _add_omitted_required(
    batches: list[tuple[_Source, ExtractionOutput, list[tuple[str, RawValue | None]]]],
) -> None:
    """R-03, BR3.4: every required key the provider left out is stored ``unresolved``, never guessed.

    Required: each document's ``poReference``, and for every line reference seen in either document
    its quantity in both documents. Placeholders for unreadable lines have no counterpart.
    """
    refs = {
        parsed[1]
        for _, _, values in batches
        for key, _ in values
        if (parsed := readiness.line_ref_of(key)) is not None
        and not parsed[1].startswith("unreadable-")
    }
    for source, _, values in batches:
        role = source.document_type
        required = [f"{role}.poReference", *(f"{role}.line.{ref}.quantity" for ref in sorted(refs))]
        present = {key for key, _ in values}
        values.extend((key, None) for key in required if key not in present)


def _store_results(
    session: Session,
    ctx: WorkspaceContext,
    job: jobs.Claimed,
    batches: list[tuple[_Source, ExtractionOutput, list[tuple[str, RawValue | None]]]],
    now: Clock,
) -> None:
    for source, output, values in batches:
        run = ExtractionRun(
            run_id=new_id(), workspace_id=ctx.workspace_id, case_id=job.case_id, document_id=source.document_id,
            job_id=job.job_id, schema_version="1", status="succeeded", started_at=now(), finished_at=now(),
            calls=output.usage.calls, tokens=output.usage.tokens,
            estimated_cost=output.usage.estimated_cost.quantize(Decimal("0.01")),
        )  # fmt: skip
        session.add(run)
        session.flush()
        for key, value in values:
            extracted = ExtractedValue(
                extracted_value_id=new_id(), run_id=run.run_id, workspace_id=ctx.workspace_id, field_key=key,
                raw_value=value.raw_value if value else None, source_document_id=source.document_id,
                page=value.page if value else None, location=None,
                quoted_text=value.quoted_text[:500] if value else None,
                confidence=Decimal(str(round(value.confidence, 3))) if value else None,
                status="proposed" if value else "unresolved",
            )  # fmt: skip
            session.add(extracted)
            session.flush()
            _upsert_confirmed(session, ctx, job.case_id, key, extracted, value)


def _existing_confirmed(
    session: Session, ctx: WorkspaceContext, case_id: str, key: str
) -> ConfirmedValue | None:
    """R-05, NFR1.1: read through the workspace-scoped repository like every other tenant read."""
    rows = scoped(session, ctx, ConfirmedValue, "confirmed_value_id").list(
        ConfirmedValue.case_id == case_id, ConfirmedValue.field_key == key
    )
    return rows[0] if rows else None


def _upsert_confirmed(
    session: Session,
    ctx: WorkspaceContext,
    case_id: str,
    key: str,
    extracted: ExtractedValue,
    value: RawValue | None,
) -> None:
    existing = _existing_confirmed(session, ctx, case_id, key)
    status = "unconfirmed" if value else "unresolved"
    if existing is None:
        session.add(
            ConfirmedValue(
                confirmed_value_id=new_id(), workspace_id=ctx.workspace_id, case_id=case_id, field_key=key,
                extracted_value_id=extracted.extracted_value_id, money_affecting=readiness.is_money_affecting(key),
                currency=None, original_value=value.raw_value if value else None,
                current_value=value.raw_value if value else None, status=status, version=1,
            )
        )  # fmt: skip
    elif existing.status in (
        "unconfirmed",
        "unresolved",
    ):  # a confirmed or corrected value is never overwritten
        existing.extracted_value_id = extracted.extracted_value_id
        existing.original_value = existing.current_value = value.raw_value if value else None
        existing.status = status
        existing.version += 1


def run_extraction(
    db: Database,
    store: DocumentStore,
    extractor: AiExtractor | None,
    context: JobContext,
    *,
    now: Clock = utc_now,
) -> None:
    """The job handler. Raises ``JobFailure`` with a short reason; stores nothing on any failure."""
    job = context.claimed
    ctx = system_context(job.workspace_id)
    if extractor is None:
        raise JobFailure("provider_unavailable")
    with db.begin() as session:
        docs = [
            _Source(
                d.document_id,
                d.document_type,
                d.page_count,
                StoredFile(d.storage_key, d.key_id, d.nonce),
            )
            for d in session.execute(
                select(Document)
                .where(
                    Document.workspace_id == ctx.workspace_id,
                    Document.case_id == job.case_id,
                    Document.document_type.in_(READ_ROLES),
                )
                .order_by(Document.document_type)
            ).scalars()
        ]
    if not docs:
        raise JobFailure("no_documents")
    batches: list[tuple[_Source, ExtractionOutput, list[tuple[str, RawValue | None]]]] = []
    for source in docs:
        try:
            data = store.get(ctx.workspace_id, source.document_id, source.stored)
        except StoreError:
            raise JobFailure("document_unreadable") from None
        pages = _page_texts(data)
        with db.begin() as session:  # the gate: checked again immediately before each provider call
            workspace = session.get(Workspace, ctx.workspace_id)
            if workspace is None or not workspace.ai_processing_enabled:
                raise JobFailure("ai_processing_off")
        try:
            output = extractor.extract_fields(
                AiGateProof(ctx.workspace_id, now()), source.document_type, pages
            )
            values = _validate(source.document_type, output, pages, source.page_count)
        except AiError as exc:
            raise JobFailure(FAILURE_REASONS.get(exc.kind, "provider_unavailable")) from None
        batches.append((source, output, values))
    _add_omitted_required(batches)
    with db.begin() as session:
        _store_results(session, ctx, job, batches, now)
        case = case_service.get_case(session, ctx, job.case_id, for_update=True)
        if case.state == "documents-ready":
            case_service.request_transition(
                session, ctx, case.case_id, "start-values-review", case.version, now=now
            )
        record(
            session, ctx, "extraction-run", case_id=job.case_id, ref=("job", job.job_id), now=now
        )
    log_event(
        "extraction_finished",
        job_id=job.job_id,
        case_id=job.case_id,
        calls=sum(b[1].usage.calls for b in batches),
        tokens=sum(b[1].usage.tokens for b in batches),
        estimated_cost=str(sum((b[1].usage.estimated_cost for b in batches), Decimal("0"))),
    )


def make_handler(
    db: Database, store: DocumentStore, extractor: AiExtractor | None, now: Clock = utc_now
) -> Callable[[JobContext], None]:
    return lambda context: run_extraction(db, store, extractor, context, now=now)
