"""Document routes (C1): list, upload (multipart, 207) and download."""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from app.documents import pdf_check, service
from app.documents.store import DocumentStore
from app.documents.upload import SEVERAL_FILES
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.errors import validation_failed

router = APIRouter()


def get_store(request: Request) -> DocumentStore:
    store: DocumentStore = request.app.state.store
    return store


@router.get("/cases/{case_id}/documents", name="list_documents")
def list_documents(case_id: str, auth: Authed, db: DbDep) -> dict[str, Any]:
    with db.begin() as s:
        return {"items": service.list_documents(s, auth.ctx, case_id)}


@router.post(
    "/cases/{case_id}/documents",
    status_code=207,
    name="upload_documents",
    max_body_size=SEVERAL_FILES,
)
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


class BuyerEmailBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=pdf_check.MAX_EMAIL_CHARACTERS)


@router.post("/cases/{case_id}/buyer-email", status_code=201, name="add_buyer_email")
def add_buyer_email(
    case_id: str, body: BuyerEmailBody, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    result = service.upload(
        db,
        get_store(request),
        auth.ctx,
        case_id,
        [("buyer-email.txt", body.text.encode())],
        "buyer-email",
        now=clock,
        check=pdf_check.check_email_text,
    )
    if result["refused"]:
        raise validation_failed(
            "text", f"The email was not added: {result['refused'][0]['reason']}."
        )
    return dict(result["accepted"][0])


@router.get("/documents/{document_id}", name="download_document")
def download_document(
    document_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> Response:
    data, name, mime_type = service.download(
        db, get_store(request), auth.ctx, document_id, now=clock
    )
    return Response(
        data,
        media_type=mime_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "no-store",
        },
    )
