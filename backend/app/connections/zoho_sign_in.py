"""Connect Zoho Books: the person signs in at Zoho, which sends them back with a code.

The ``state`` that travels along is signed and names the workspace, the person and a time, so an
answer that somebody else started cannot be put into this workspace. Zoho keeps its customers in
several countries; the only addresses used are the ones listed here, never one from the answer.
Only reading is asked for.
"""

from __future__ import annotations

import hashlib
import hmac
from datetime import timedelta
from urllib.parse import urlencode

from app.connections import calls
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.errors import AppError, conflict, validation_failed
from app.settings import Settings

NAME = "Zoho Books"
VALID_FOR = timedelta(minutes=15)
SCOPES = tuple(
    f"ZohoBooks.{part}.READ"
    for part in ("settings", "contacts", "salesorders", "invoices", "customerpayments")
)
# Where an account lives, by the ``location`` Zoho names: its sign-in and its data.
CENTRES = {
    "in": ("https://accounts.zoho.in", "https://www.zohoapis.in"),
    "us": ("https://accounts.zoho.com", "https://www.zohoapis.com"),
    "eu": ("https://accounts.zoho.eu", "https://www.zohoapis.eu"),
    "au": ("https://accounts.zoho.com.au", "https://www.zohoapis.com.au"),
    "jp": ("https://accounts.zoho.jp", "https://www.zohoapis.jp"),
    "ca": ("https://accounts.zohocloud.ca", "https://www.zohoapis.ca"),
    "sa": ("https://accounts.zoho.sa", "https://www.zohoapis.sa"),
}
TRY_AGAIN = "Zoho did not finish the sign-in. Start again from Settings."


def configured(settings: Settings) -> bool:
    return bool(settings.zoho_client_id and settings.zoho_client_secret.get_secret_value())


def _return_address(settings: Settings) -> str:
    return f"{settings.app_origin}/connect/zoho"


def _signature(settings: Settings, text: str) -> str:
    secret = settings.session_secret.get_secret_value().encode()
    return hmac.new(secret, f"zoho-connect|{text}".encode(), hashlib.sha256).hexdigest()


def _state(settings: Settings, ctx: WorkspaceContext, until: int) -> str:
    text = f"{ctx.workspace_id}|{ctx.user_id}|{until}"
    return f"{until}.{_signature(settings, text)}"


def start(settings: Settings, ctx: WorkspaceContext, *, now: Clock = utc_now) -> str:
    """The page at Zoho where the person agrees."""
    if not configured(settings):
        raise conflict("not_available", "Zoho Books is not set up on this server yet.")
    query = {
        "response_type": "code",
        "client_id": settings.zoho_client_id,
        "scope": ",".join(SCOPES),
        "redirect_uri": _return_address(settings),
        "access_type": "offline",
        "prompt": "consent",  # without it a second connection gets no lasting key
        "state": _state(settings, ctx, int((now() + VALID_FOR).timestamp())),
    }
    return f"{CENTRES['in'][0]}/oauth/v2/auth?{urlencode(query)}"


def _check_state(settings: Settings, ctx: WorkspaceContext, state: str, now: Clock) -> None:
    until = state.partition(".")[0]
    if not (until.isascii() and until.isdigit() and len(until) < 12):
        raise validation_failed("state", TRY_AGAIN)
    expected = _state(settings, ctx, int(until))
    if not hmac.compare_digest(expected.encode(), state.encode()) or int(until) < now().timestamp():
        raise validation_failed("state", TRY_AGAIN)


def finish(
    settings: Settings,
    ctx: WorkspaceContext,
    *,
    code: str,
    state: str,
    location: str,
    now: Clock = utc_now,
) -> dict[str, str]:
    """Swap the code for the lasting key."""
    _check_state(settings, ctx, state, now)
    if location not in CENTRES:
        raise validation_failed("location", "That Zoho country is not supported.")
    answer = token(
        settings,
        location,
        {
            "grant_type": "authorization_code",
            "redirect_uri": _return_address(settings),
            "code": code,
        },
    )
    lasting = answer.get("refresh_token")
    if not lasting:
        raise AppError("conflict", TRY_AGAIN, {"reason": "connection_failed"})
    return {"centre": location, "refreshToken": lasting, **fresh(answer, now)}


def token(settings: Settings, centre: str, form: dict[str, str]) -> dict[str, str]:
    body = calls.fetch(
        NAME,
        "POST",
        f"{CENTRES[centre][0]}/oauth/v2/token",
        data={
            **form,
            "client_id": settings.zoho_client_id,
            "client_secret": settings.zoho_client_secret.get_secret_value(),
        },
    )
    return {k: str(v) for k, v in calls.as_json(NAME, body).items()}


def fresh(answer: dict[str, str], now: Clock) -> dict[str, str]:
    """The short-lived key and when to ask for the next one. Zoho says no with a normal answer."""
    if not answer.get("access_token"):
        raise calls.ProviderError(
            "Zoho Books did not accept the connection. An Owner can connect it again in Settings.",
            401,
        )
    seconds = answer.get("expires_in", "")
    lasts = min(int(seconds), 3600) if seconds.isdigit() else 3600
    until = int(now().timestamp()) + lasts - 120
    return {"accessToken": answer["access_token"], "accessUntil": str(until)}


def revoke(values: dict[str, str]) -> None:
    """Tell Zoho as well. If it cannot be told, our copy is gone all the same."""
    centre, lasting = values.get("centre", ""), values.get("refreshToken")
    if centre not in CENTRES or not lasting:
        return
    try:
        url = f"{CENTRES[centre][0]}/oauth/v2/token/revoke"
        calls.send(NAME, "POST", url, params={"token": lasting})
    except calls.ProviderError:
        return
