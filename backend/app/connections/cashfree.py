"""Ask the GST register about a number, through the business's own Cashfree account.

Cashfree charges its customer for each check, so a check is only made when a person asks for one.
Nothing but the GST number is sent.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.connections import calls, service
from app.connections.calls import ProviderError
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import validation_failed
from app.settings import Settings

NAME = "Cashfree"
KIND = "gst-check"
LIVE = "https://api.cashfree.com/verification/gstin"
TEST = "https://sandbox.cashfree.com/verification/gstin"


@dataclass(frozen=True)
class GstAnswer:
    status: str  # one of GST_STATUSES
    legal_name: str | None


def _is_test(client_id: str, client_secret: str) -> bool:
    """Cashfree writes into its keys which of its two systems they are for."""
    return client_id.upper().startswith("TEST") or "_test_" in client_secret


def connect(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    client_id: str,
    client_secret: str,
    *,
    now: Clock = utc_now,
) -> None:
    """The keys are not tried here: Cashfree has no free question to try them with."""
    client_id, client_secret = client_id.strip(), client_secret.strip()
    for field, value in (("clientId", client_id), ("clientSecret", client_secret)):
        if not value or not value.isascii() or not value.isprintable() or " " in value:
            raise validation_failed(field, "Copy the whole key from Cashfree, without spaces.")
    which = "test" if _is_test(client_id, client_secret) else "live"
    label = f"the {which} Cashfree account with the key ending in {client_id[-4:]}"
    values = {"clientId": client_id, "clientSecret": client_secret}
    service.save(db, ctx, settings, KIND, label, values, now=now)


def _answer(number: str, status: int, body: bytes) -> GstAnswer:
    if status == 403 and b"ip_validation_failed" in body:
        raise ProviderError(
            "Cashfree does not know this server yet. Allow its address in the Cashfree dashboard.",
            status,
        )
    if status == 422 and b"insufficient_balance" in body:
        raise ProviderError("The Cashfree account has no balance left for checks.", status)
    if status != 200:
        raise ProviderError(calls.refusal(NAME, status), status)
    found = calls.as_json(NAME, body)
    if found.get("valid") is not True:
        return GstAnswer("not-found", None)
    if str(found.get("GSTIN", "")).upper() != number:
        raise ProviderError(f"{NAME} answered about another GST number.")
    active = str(found.get("gst_in_status", "")).casefold() == "active"
    name = " ".join(str(found.get("legal_name_of_business") or "").split())[:200]
    return GstAnswer("active" if active else "not-active", name or None)


def ask(
    db: Database, ctx: WorkspaceContext, settings: Settings, number: str, *, now: Clock = utc_now
) -> GstAnswer:
    with service.in_use(db, ctx, settings, KIND, now=now) as opened:
        client_id, secret = opened.values["clientId"], opened.values["clientSecret"]
        status, body = calls.send(
            NAME,
            "POST",
            TEST if _is_test(client_id, secret) else LIVE,
            headers={"x-client-id": client_id, "x-client-secret": secret},
            json={"GSTIN": number},
        )
        return _answer(number, status, body)
