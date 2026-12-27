"""Compliance document routes: records, their copies, case documents and the exception pack."""

from __future__ import annotations

from collections.abc import Iterator
from typing import IO, Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse

from app.compliance import records
from app.compliance.cases import Period
from app.compliance.pack import build_pack
from app.compliance.schemas import CaseDocumentsBody, CasesView, RecordBody, RecordsView
from app.compliance.view import cases_view, records_view
from app.documents.router import get_store
from app.documents.upload import ONE_FILE, file_bytes
from app.identity.deps import Authed, ClockDep, DbDep
from app.platform.errors import validation_failed
from app.rules.dates import india_today, parse_date

router = APIRouter()

Text = Annotated[str, Form(max_length=500)]
Upload = Annotated[UploadFile, File()]
Day = Annotated[str, Query(max_length=40)]
First = Annotated[str, Query(alias="from", max_length=40)]
_CHUNK = 64 * 1024


def _period(first: str, last: str) -> Period:
    days = []
    for text, field in ((first, "from"), (last, "to")):
        day = parse_date(text)
        if text and day is None:
            raise validation_failed(field, "Enter a date as YYYY-MM-DD.")
        days.append(day)
    if days[0] and days[1] and days[1] < days[0]:
        raise validation_failed("to", "The last day is before the first day.")
    return Period(*days)


def _records(db: DbDep, auth: Authed, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        return records_view(s, auth.ctx, today=india_today(clock()))


@router.get("/compliance/records", response_model=RecordsView, name="list_required_records")
def get_records(auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    return _records(db, auth, clock)


@router.get("/compliance/cases", response_model=CasesView, name="check_case_documents")
def get_cases(auth: Authed, db: DbDep, first: First = "", to: Day = "") -> dict[str, Any]:
    period = _period(first, to)
    with db.begin() as s:
        return cases_view(s, auth.ctx, period=period)


@router.post(
    "/compliance/records", status_code=201, response_model=RecordsView, name="require_record"
)
def post_record(body: RecordBody, auth: Authed, db: DbDep, clock: ClockDep) -> dict[str, Any]:
    with db.begin() as s:
        records.require_record(
            s, auth.ctx, name=body.name, vendor_name=body.vendorName, remind_days=body.remindDays,
            now=clock,
        )  # fmt: skip
    return _records(db, auth, clock)


@router.delete(
    "/compliance/records/{required_id}",
    response_model=RecordsView,
    name="stop_requiring_record",
)
def delete_record(
    required_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    records.stop_requiring(db, get_store(request), auth.ctx, required_id, now=clock)
    return _records(db, auth, clock)


@router.post(
    "/compliance/records/{required_id}/copies",
    status_code=201,
    response_model=RecordsView,
    name="add_record_copy",
    max_body_size=ONE_FILE,
)
def post_copy(
    required_id: str,
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    file: Upload,
    number: Text = "",
    validFrom: Text = "",  # noqa: N803 - contract field name
    expiresOn: Text = "",  # noqa: N803 - contract field name
    noExpiry: Annotated[bool, Form()] = False,  # noqa: N803 - contract field name
) -> dict[str, Any]:
    new = records.NewCopy(
        file.filename or "", file_bytes(file), number, validFrom, expiresOn, noExpiry
    )
    records.add_copy(db, get_store(request), auth.ctx, required_id, new, now=clock)
    return _records(db, auth, clock)


@router.delete(
    "/compliance/copies/{copy_id}", response_model=RecordsView, name="remove_record_copy"
)
def delete_copy(
    copy_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> dict[str, Any]:
    records.remove_copy(db, get_store(request), auth.ctx, copy_id, now=clock)
    return _records(db, auth, clock)


@router.get("/compliance/copies/{copy_id}/file", name="download_record_copy")
def get_copy_file(
    copy_id: str, request: Request, auth: Authed, db: DbDep, clock: ClockDep
) -> Response:
    data, name, mime_type = records.open_copy(db, get_store(request), auth.ctx, copy_id, now=clock)
    return Response(data, media_type=mime_type, headers=_attachment(name))


@router.put("/compliance/case-documents", status_code=204, name="choose_case_documents")
def put_case_documents(body: CaseDocumentsBody, auth: Authed, db: DbDep, clock: ClockDep) -> None:
    with db.begin() as s:
        records.choose_case_documents(s, auth.ctx, body.documents, now=clock)


def _attachment(name: str) -> dict[str, str]:
    return {
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store",
    }


def _chunks(file: IO[bytes]) -> Iterator[bytes]:
    with file:
        while chunk := file.read(_CHUNK):
            yield chunk


@router.get("/compliance/pack", name="download_exception_pack")
def get_pack(
    request: Request,
    auth: Authed,
    db: DbDep,
    clock: ClockDep,
    first: First = "",
    to: Day = "",
) -> StreamingResponse:
    file = build_pack(db, get_store(request), auth.ctx, _period(first, to), now=clock)
    name = f"exception-pack-{india_today(clock()).isoformat()}.zip"
    return StreamingResponse(_chunks(file), media_type="application/zip", headers=_attachment(name))
