"""Company-knowledge routes: the documents, their approval, and the search."""

from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response

from app.audit.gate import authorize
from app.documents.router import get_store
from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.knowledge import library
from app.knowledge.schemas import Audience, Kind, LibraryView, SearchBody, SearchView
from app.knowledge.view import library_view, search_view

router = APIRouter()


def _library(db: DbDep, auth: Authed) -> dict[str, Any]:
    with db.begin() as s:
        return library_view(s, auth.ctx)


@router.get("/knowledge/documents", response_model=LibraryView, name="list_company_documents")
def get_documents(auth: Authed, db: DbDep) -> dict[str, Any]:
    return _library(db, auth)


@router.post(
    "/knowledge/documents",
    status_code=201,
    response_model=LibraryView,
    name="add_company_document",
    max_body_size=ONE_FILE,
)
def post_document(
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Annotated[UploadFile, File()],
    title: Annotated[str, Form(max_length=500)],
    kind: Annotated[Kind, Form()],
    audience: Annotated[Audience, Form()] = "everyone",
) -> dict[str, Any]:
    new = library.NewDocument(file.filename or "", file_bytes(file), title, kind, audience)
    library.add_document(db, get_store(request), auth.ctx, new, now=clock)
    return _library(db, auth)


@router.post(
    "/knowledge/documents/{document_id}/approval",
    response_model=LibraryView,
    name="approve_company_document",
)
def post_approval(document_id: str, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-knowledge", now=clock)
    with db.begin() as s:
        library.approve(s, auth.ctx, document_id, now=clock)
    return _library(db, auth)


@router.delete(
    "/knowledge/documents/{document_id}",
    response_model=LibraryView,
    name="remove_company_document",
)
def delete_document(
    document_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-knowledge", now=clock)
    library.remove(db, get_store(request), auth.ctx, document_id, now=clock)
    return _library(db, auth)


@router.get("/knowledge/documents/{document_id}/file", name="download_company_document")
def get_file(
    document_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> Response:
    data, name, mime_type = library.open_document(
        db, get_store(request), auth.ctx, document_id, now=clock
    )
    headers = {
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store",
    }
    return Response(data, media_type=mime_type, headers=headers)


@router.post("/knowledge/search", response_model=SearchView, name="search_company_knowledge")
def post_search(body: SearchBody, auth: Authed, db: DbDep) -> dict[str, Any]:
    """A POST, so what a person looks for stays out of addresses and server logs."""
    with db.begin() as s:
        return search_view(s, auth.ctx, body.question)
