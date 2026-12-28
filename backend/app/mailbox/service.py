"""The connected mailbox, seen from one case: only what the buyer's saved contacts wrote.

Nothing is stored. A person opens a message and it goes the way of any saved email from there: they
see what is in it and choose what belongs to the case.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

from app.case import service as case_service
from app.case.directory import buyer_contacts
from app.connections import service as connections
from app.connections.calls import ProviderError
from app.documents.pdf_check import MAX_BYTES
from app.identity.security import is_valid_email, normalise_email
from app.mailbox import imap
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import not_found, validation_failed
from app.rules.dates import india_today
from app.settings import Settings

KIND = "mailbox"
DAYS = 180
MESSAGES = 25
CONTACTS = 10  # each is a question of its own to the mail server
_HOST = re.compile(
    r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]"
)


def connect(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    host: str,
    address: str,
    secret: str,
    *,
    now: Clock = utc_now,
) -> None:
    """Keep the password only when the mail server takes it."""
    host, address = host.strip().lower(), normalise_email(address)
    if not _HOST.fullmatch(host):
        raise validation_failed("host", "Enter the name of the mail server, like imap.gmail.com.")
    if not is_valid_email(address):
        raise validation_failed("address", "Enter a valid email address.")
    secret = secret.strip()
    if not secret or not secret.isascii() or not secret.isprintable():
        raise validation_failed("password", "Copy the app password as your mail provider shows it.")
    try:
        imap.check(host, address, secret)
    except ProviderError as exc:
        raise validation_failed(
            "password" if exc.status_code == 401 else "host", exc.message
        ) from exc
    values = {"host": host, "address": address, "password": secret}
    connections.save(db, ctx, settings, KIND, address, values, now=now)


def _senders(db: Database, ctx: WorkspaceContext, case_id: str) -> list[str]:
    with db.begin() as session:
        case = case_service.get_case(session, ctx, case_id)
        return [c.email for c in buyer_contacts(session, ctx, case.buyer_id)][:CONTACTS]


def messages(
    db: Database, ctx: WorkspaceContext, settings: Settings, case_id: str, *, now: Clock = utc_now
) -> dict[str, Any]:
    senders = _senders(db, ctx, case_id)
    if not senders:
        return {"messages": [], "hasContacts": False}
    since = india_today(now()) - timedelta(days=DAYS)
    with connections.in_use(db, ctx, settings, KIND, now=now) as opened:
        v = opened.values
        found = imap.newest_from(v["host"], v["address"], v["password"], senders, since, MESSAGES)
    return {
        "messages": [
            {
                "messageId": f.uid,
                "senderAddress": f.sender,
                "subject": f.subject,
                "sent": f.sent,
                "tooLarge": f.size > MAX_BYTES,
            }
            for f in found
        ],
        "hasContacts": True,
    }


def message(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    case_id: str,
    message_id: int,
    *,
    now: Clock = utc_now,
) -> bytes:
    senders = _senders(db, ctx, case_id)
    with connections.in_use(db, ctx, settings, KIND, now=now) as opened:
        v = opened.values
        whole = imap.message_from(v["host"], v["address"], v["password"], senders, message_id)
    if whole is None:
        raise not_found("The message")
    return whole
