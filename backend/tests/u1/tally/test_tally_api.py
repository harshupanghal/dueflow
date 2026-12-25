"""Tally files through the API: a draft saves nothing, and stock goes in like a CSV."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.fulfilment import tally_draft
from app.platform.models import SalesOrder
from tests.u1.fulfilment.test_orders_api import TODAY, _add, env
from tests.u1.tally.samples import entry, stock, voucher, vouchers

__all__ = ["env"]
pytestmark = pytest.mark.db


def _draft(client, data: bytes):
    return client.post("/v1/orders/tally-drafts", files={"file": ("DayBook.xml", data, "text/xml")})


def test_a_draft_matches_buyers_and_saves_nothing(env) -> None:
    client, _, db, buyer = env
    assert _add(client, buyer, "z-1").status_code == 201
    tomorrow = (TODAY + timedelta(days=1)).strftime("%Y%m%d")
    line = entry("GEAR-1", "40 Nos")
    r = _draft(
        client,
        vouchers(
            voucher(line, party="ZENITH"),
            voucher(line, party="Globex", reference="G-1", day="20260301"),
            voucher(line, reference="Z-2", day=tomorrow),
            voucher(entry("x" * 61, "1 Nos"), reference="Z-3"),
        ),
    )
    assert r.status_code == 200, r.text
    first, new, future, long = r.json()["orders"]
    assert (first["buyerId"], first["alreadyAdded"], first["problem"]) == (buyer, True, None)
    assert (first["orderedOn"], first["dueOn"]) == ("2026-01-05", "2026-01-15")
    assert first["lines"] == [{"item": "GEAR-1", "unit": "nos", "quantity": "40"}]
    assert (new["buyerId"], new["alreadyAdded"], new["dueOn"]) == (None, False, None)
    assert "future" in future["problem"] and "60 characters" in long["problem"]
    with db.begin() as s:
        assert s.scalar(select(func.count()).select_from(SalesOrder)) == 1


def test_a_file_that_cannot_be_used_is_refused_in_words(env, monkeypatch) -> None:
    client, *_ = env
    monkeypatch.setattr(tally_draft, "MAX_ORDERS", 1)
    monkeypatch.setattr(tally_draft, "MAX_ROWS", 1)
    two = voucher(entry("A", "1 Nos"), entry("B", "1 Nos"))
    assert "more than 1 items" in _draft(client, vouchers(two)).json()["orders"][0]["problem"]
    for data, words in ((b"item,qty\nA,1\n", "could not be read"), (vouchers(two, two), "up to 1")):
        r = _draft(client, data)
        assert (r.status_code, words in r.text) == (422, True)


def test_a_stock_summary_is_a_stock_count(env) -> None:
    client, *_ = env
    r = client.post(
        "/v1/signals/stock",
        data={"asOf": TODAY.isoformat()},
        files={"file": ("StkSum.xml", stock(("ROD", "40.5 Kg")), "text/xml")},
    )
    assert r.status_code == 201, r.text
