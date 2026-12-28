"""Read what Razorpay paid out, with a key the business made in its own dashboard. Only reading."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

from app.connections import calls, service
from app.connections.calls import ProviderError
from app.platform.context import Clock, WorkspaceContext, utc_now
from app.platform.db import Database
from app.platform.errors import validation_failed
from app.rules.dates import india_today
from app.settings import Settings

NAME = "Razorpay"
SETTLED = "https://api.razorpay.com/v1/settlements/recon/combined"
PAGE = 1000  # the most Razorpay gives at once
PAGES = 5
_KEY = re.compile(r"rzp_(live|test)_[A-Za-z0-9]{6,40}")


class Razorpay:
    def __init__(self, key_id: str, key_secret: str) -> None:
        self._auth = (key_id, key_secret)

    def _page(self, month: date, count: int, skip: int) -> list[Any]:
        query = {
            "year": str(month.year),
            "month": f"{month.month:02d}",
            "count": str(count),
            "skip": str(skip),
        }
        body = calls.fetch(NAME, "GET", SETTLED, params=query, auth=self._auth)
        items = calls.as_json(NAME, body).get("items")
        if not isinstance(items, list):
            raise ProviderError(f"{NAME} sent an answer that could not be read.")
        return items

    def check(self, month: date) -> None:
        self._page(month, 1, 0)

    def settled(self, month: date) -> tuple[list[Any], bool]:
        """Every payment and refund settled in the month, and whether that is all of them."""
        found: list[Any] = []
        for number in range(PAGES):
            page = self._page(month, PAGE, number * PAGE)
            found += page
            if len(page) < PAGE:
                return found, True
        return found, False


def connect(
    db: Database,
    ctx: WorkspaceContext,
    settings: Settings,
    key_id: str,
    key_secret: str,
    *,
    now: Clock = utc_now,
) -> None:
    """Keep the key only when Razorpay takes it."""
    key_id, key_secret = key_id.strip(), key_secret.strip()
    kind = _KEY.fullmatch(key_id)
    if kind is None:
        raise validation_failed("keyId", "A Razorpay key id starts with rzp_live_ or rzp_test_.")
    try:
        Razorpay(key_id, key_secret).check(india_today(now()))
    except ProviderError as exc:
        if exc.status_code in (401, 403):
            raise validation_failed("keySecret", "Razorpay did not accept this key.") from exc
        raise
    label = f"the {kind[1]} account with the key ending in {key_id[-4:]}"
    values = {"keyId": key_id, "keySecret": key_secret}
    service.save(db, ctx, settings, "razorpay", label, values, now=now)


@contextmanager
def razorpay(
    db: Database, ctx: WorkspaceContext, settings: Settings, *, now: Clock = utc_now
) -> Iterator[Razorpay]:
    with service.in_use(db, ctx, settings, "razorpay", now=now) as opened:
        yield Razorpay(opened.values["keyId"], opened.values["keySecret"])
