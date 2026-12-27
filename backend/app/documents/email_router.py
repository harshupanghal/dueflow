"""Routes for a saved email: show what is in it, then add the files a person chose to the case."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, Request, UploadFile
from pydantic import BaseModel

from app.case import service as case_service
from app.case.directory import buyer_contacts
from app.documents import service
from app.documents.email_file import EmailFile, EmailFileError, read_email
from app.documents.pdf_check import check_file
from app.documents.router import get_store
from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.errors import validation_failed

router = APIRouter()


class EmailAttachment(BaseModel):
    index: int  # its place in the email, to choose it by
    name: str
    sizeBytes: int  # noqa: N815
    refused: str | None  # why it cannot be a case document; null when it can


class EmailView(BaseModel):
    senderName: str  # noqa: N815
    senderAddress: str  # noqa: N815
    senderIsContact: bool  # noqa: N815 - of this case's buyer; the file only claims who sent it
    subject: str
    sentAt: str | None  # noqa: N815
    text: str
    earlier: str
    attachments: list[EmailAttachment]


class AddedFile(BaseModel):
    documentId: str  # noqa: N815
    name: str


class RefusedFile(BaseModel):
    name: str
    reason: str


class AddedFiles(BaseModel):
    accepted: list[AddedFile]
    refused: list[RefusedFile]


DocumentKind = Literal["po", "invoice", "delivery-evidence", "buyer-receipt", "other"]


def _email(file: UploadFile) -> EmailFile:
    try:
        return read_email(file_bytes(file))
    except EmailFileError as exc:
        raise validation_failed("file", str(exc)) from exc


@router.post(
    "/cases/{case_id}/email-file",
    response_model=EmailView,
    name="read_email_file",
    max_body_size=ONE_FILE,
)
def post_email_file(
    case_id: str, auth: Authed, db: DbDep, file: Annotated[UploadFile, File()]
) -> dict[str, Any]:
    """Reads the file and keeps nothing: a person decides what of it belongs to the case."""
    with db.begin() as s:
        case = case_service.get_case(s, auth.ctx, case_id)
        known = {c.email.casefold() for c in buyer_contacts(s, auth.ctx, case.buyer_id)}
    email = _email(file)
    return {
        "senderName": email.sender_name,
        "senderAddress": email.sender_address,
        "senderIsContact": email.sender_address.casefold() in known,
        "subject": email.subject,
        "sentAt": email.sent_at,
        "text": email.text,
        "earlier": email.earlier,
        "attachments": [
            {
                "index": i,
                "name": service.clean_name(a.name),
                "sizeBytes": len(a.data),
                "refused": check_file(a.data).reason,
            }
            for i, a in enumerate(email.attachments)
        ],
    }


@router.post(
    "/cases/{case_id}/email-file/documents",
    status_code=207,
    response_model=AddedFiles,
    name="add_email_documents",
    max_body_size=ONE_FILE,
)
def post_email_documents(
    case_id: str,
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Annotated[UploadFile, File()],
    index: Annotated[list[int], Form(max_length=10)],
    documentType: Annotated[list[DocumentKind], Form(max_length=10)],  # noqa: N803
) -> dict[str, Any]:
    """The chosen attachments, each with its type, through the same checks as any upload."""
    files = _email(file).attachments
    if len(index) != len(documentType) or len(set(index)) != len(index):
        raise validation_failed("documentType", "Choose one type for each file.")
    if any(not 0 <= i < len(files) for i in index):
        raise validation_failed("index", "The email has no such file.")
    result: dict[str, list[Any]] = {"accepted": [], "refused": []}
    for i, kind in zip(index, documentType, strict=True):
        chosen = [(files[i].name, files[i].data)]
        done = service.upload(db, get_store(request), auth.ctx, case_id, chosen, kind, now=clock)
        result["accepted"] += done["accepted"]
        result["refused"] += done["refused"]
    return result
