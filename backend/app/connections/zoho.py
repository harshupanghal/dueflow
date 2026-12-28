"""Read from Zoho Books. There is no way to write: only GET requests, and only read permissions."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.connections import calls, service, zoho_sign_in
from app.connections.zoho_sign_in import CENTRES, NAME
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import validation_failed
from app.settings import Settings

PAGE = 200  # the most Zoho gives at once
_ID = re.compile(r"[0-9]{1,30}")


def record_id(value: str, field: str) -> str:
    """Zoho's own numbers are digits. They become part of an address, so nothing else may pass."""
    if not _ID.fullmatch(value):
        raise validation_failed(field, "That is not a Zoho Books record.")
    return value


class ZohoBooks:
    def __init__(self, centre: str, access_token: str, organisation_id: str) -> None:
        self._base = f"{CENTRES[centre][1]}/books/v3"
        self._headers = {"Authorization": f"Zoho-oauthtoken {access_token}"}
        self._organisation = organisation_id

    def _fetch(self, path: str, **query: str) -> bytes:
        if self._organisation:
            query["organization_id"] = self._organisation
        return calls.fetch(NAME, "GET", f"{self._base}{path}", params=query, headers=self._headers)

    def get(self, path: str, key: str, **query: str) -> Any:
        found = calls.as_json(NAME, self._fetch(path, **query)).get(key)
        if found is None:
            raise calls.ProviderError(f"{NAME} sent an answer that could not be read.")
        return found

    def page(self, path: str, key: str, number: int, **query: str) -> tuple[list[Any], bool]:
        """One page of a list, and whether there is another."""
        body = self._fetch(path, page=str(number), per_page=str(PAGE), **query)
        answer = calls.as_json(NAME, body)
        rows, context = answer.get(key), answer.get("page_context") or {}
        if not isinstance(rows, list) or not isinstance(context, dict):
            raise calls.ProviderError(f"{NAME} sent an answer that could not be read.")
        return [r for r in rows if isinstance(r, dict)], context.get("has_more_page") is True

    def rows(self, path: str, key: str, pages: int, **query: str) -> tuple[list[Any], bool]:
        """Up to so many pages, and whether there is more than that."""
        found: list[Any] = []
        more = True
        for number in range(1, pages + 1):
            rows, more = self.page(path, key, number, **query)
            found += rows
            if not more:
                break
        return found, more

    def invoice_pdf(self, invoice_id: str) -> bytes:
        return self._fetch(f"/invoices/{invoice_id}", accept="pdf")

    def organisations(self) -> list[tuple[str, str]]:
        rows = self.get("/organizations", "organizations")
        return [(str(r["organization_id"]), str(r["name"])) for r in rows if _named(r)]


def _named(row: Any) -> bool:
    return (
        isinstance(row, dict)
        and bool(_ID.fullmatch(str(row.get("organization_id", ""))))
        and bool(row.get("name"))
    )


def _signed_in(
    settings: Settings, opened: service.Opened, now: Clock, organisation: str | None = None
) -> ZohoBooks:
    """With a short-lived key that is renewed only when it has run out: Zoho gives out only a few
    of them in ten minutes."""
    values = opened.values
    if int(values.get("accessUntil", "0")) <= now().timestamp():
        form = {"grant_type": "refresh_token", "refresh_token": values["refreshToken"]}
        answer = zoho_sign_in.token(settings, values["centre"], form)
        opened.changed.update(zoho_sign_in.fresh(answer, now))
        values = {**values, **opened.changed}
    chosen = values.get("organisation", "") if organisation is None else organisation
    return ZohoBooks(values["centre"], values["accessToken"], chosen)


@contextmanager
def zoho_books(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> Iterator[ZohoBooks]:
    """The connected company."""
    with service.in_use(db, ctx, settings, "zoho", now=now) as opened:
        yield _signed_in(settings, opened, now)


def connect(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    *,
    code: str,
    state: str,
    location: str,
    now: Clock = utc_now,
) -> None:
    values = zoho_sign_in.finish(settings, ctx, code=code, state=state, location=location, now=now)
    companies = ZohoBooks(values["centre"], values["accessToken"], "").organisations()
    if not companies:
        zoho_sign_in.revoke(values)
        raise calls.ProviderError("That Zoho account has no company in Zoho Books.")
    organisation, name = companies[0]
    values["organisation"] = organisation
    service.save(db, ctx, settings, "zoho", name, values, now=now)


def choose_company(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    organisation: str,
    *,
    now: Clock = utc_now,
) -> None:
    """One sign-in at Zoho can open several companies."""
    with service.in_use(db, ctx, settings, "zoho", now=now) as opened:
        companies = dict(_signed_in(settings, opened, now, organisation="").organisations())
        name = companies.get(organisation)
        if name is None:
            raise validation_failed("organisationId", "That company is not in this Zoho account.")
        opened.changed["organisation"] = organisation
    service.rename(db, ctx, "zoho", name, now=now)


def all_companies(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> list[tuple[str, str]]:
    with service.in_use(db, ctx, settings, "zoho", now=now) as opened:
        return _signed_in(settings, opened, now, organisation="").organisations()
