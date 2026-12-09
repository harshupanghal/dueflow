"""Document routes (C1): list, upload (multipart, 207) and download."""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select

from app.case import directory
from app.case import service as case_service
from app.documents import pdf_check, service
from app.documents.store import DocumentStore
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.models import Document

router = APIRouter()


def get_store(request: Request) -> DocumentStore:
    store: DocumentStore = request.app.state.store
    return store


@router.get("/cases/{case_id}/documents", name="list_documents")
def list_documents(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        case_service.get_case(s, auth.ctx, case_id)
        docs = s.execute(
            select(Document)
            .where(Document.workspace_id == auth.ctx.workspace_id, Document.case_id == case_id)
            .order_by(Document.uploaded_at, Document.document_id)
        ).scalars()
        return {"items": [directory.document_view(d) for d in docs]}


@router.post("/cases/{case_id}/documents", status_code=207, name="upload_documents")
def upload_documents(
    case_id: str,
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    files: Annotated[list[UploadFile], File()],
    documentType: Annotated[str, Form()] = "other",  # noqa: N803 - contract field name
) -> JSONResponse:
    payload: list[tuple[str, bytes]] = []
    for upload in files[: pdf_check.MAX_FILES_PER_CASE + 1]:
        payload.append((upload.filename or "", upload.file.read(pdf_check.MAX_BYTES + 1)))
    result = service.upload(
        db, get_store(request), auth.ctx, case_id, payload, documentType, now=clock
    )
    for extra in files[pdf_check.MAX_FILES_PER_CASE + 1 :]:
        result["refused"].append(
            {"name": service.clean_name(extra.filename or ""), "reason": "too_many_files"}
        )
    return JSONResponse(result, status_code=207)


@router.get("/documents/{document_id}", name="download_document")
def download_document(
    document_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> Response:
    data, name = service.download(db, get_store(request), auth.ctx, document_id, now=clock)
    return Response(
        data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "no-store",
        },
    )
