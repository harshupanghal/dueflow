"""Routes for the connected mailbox."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Path, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.audit.gate import authorize
from app.connections.router import ConnectionsView, connections_view
from app.identity.deps import Authed, ClockDep, DbDep, SettingsDep
from app.mailbox import service

router = APIRouter()


class MailboxBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    host: str = Field(min_length=1, max_length=253)
    address: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=200)


class MailboxMessage(BaseModel):
    messageId: int  # noqa: N815 - contract field names
    senderAddress: str  # noqa: N815
    subject: str
    sent: str  # as the message says it
    tooLarge: bool  # noqa: N815


class MailboxMessages(BaseModel):
    messages: list[MailboxMessage]  # newest first
    hasContacts: bool  # noqa: N815 - without one there is nobody to look for


@router.post(
    "/connections/mailbox",
    status_code=201,
    response_model=ConnectionsView,
    name="connect_mailbox",
)
def connect_mailbox(
    body: MailboxBody, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    authorize(db, auth.ctx, "manage-sources", now=clock)
    secret = body.password.get_secret_value()
    service.connect(db, auth.ctx, settings, body.host, body.address, secret, now=clock)
    return connections_view(db, auth.ctx, settings)


@router.get(
    "/cases/{case_id}/mailbox", response_model=MailboxMessages, name="list_mailbox_messages"
)
def list_messages(
    case_id: str, auth: Authed, db: DbDep, settings: SettingsDep, clock: ClockDep
) -> dict[str, Any]:
    return service.messages(db, auth.ctx, settings, case_id, now=clock)


@router.get("/cases/{case_id}/mailbox/{message_id}", name="get_mailbox_message")
def get_message(
    case_id: str,
    message_id: Annotated[int, Path(ge=1, lt=2**32)],
    auth: Authed,
    db: DbDep,
    settings: SettingsDep,
    clock: ClockDep,
) -> Response:
    whole = service.message(db, auth.ctx, settings, case_id, message_id, now=clock)
    return Response(
        whole,
        media_type="application/octet-stream",
        headers={
            "Content-Disposition": 'attachment; filename="message.eml"',
            "Cache-Control": "no-store",
        },
    )
