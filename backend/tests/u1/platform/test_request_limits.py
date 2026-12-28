"""What a request may hold, what other sites may do with our pages, and how often costly work runs."""

from __future__ import annotations

import time

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.approval import send_flow
from app.documents.tally import is_tally
from app.documents.word_table import LONGEST_TITLE, Word, columns_in
from app.extraction import reply_router
from app.extraction import router as extraction_router
from app.identity import security as sec
from app.main import PAGE_POLICY, TEXT_BYTES, create_app
from app.platform.db import Database
from app.procurement.page_lines import _number
from app.routers_registry import all_routers
from app.settings import Settings
from tests.u1.apihelp import new_case, signed_in


@pytest.fixture()
def owner(settings: Settings, migrated_db: Database, tmp_path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, _ = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client


def test_every_route_that_takes_a_file_says_how_much_and_no_other_does() -> None:
    routes = [r for router in all_routers() for r in router.routes if isinstance(r, APIRoute)]
    assert len(routes) > 80
    for route in routes:
        kinds = [p.field_info.annotation for p in _body(route)]
        takes_file = any("UploadFile" in str(kind) or kind is bytes for kind in kinds)
        assert (route.max_body_size is not None) == takes_file, route.path


def _body(route: APIRoute):
    return route.dependant.body_params


@pytest.mark.db
def test_a_request_that_is_too_large_is_refused_before_anyone_signs_in(
    settings: Settings, migrated_db: Database
) -> None:
    client = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)
    said = client.post("/v1/auth/login", content=b"x" * (TEXT_BYTES + 1))
    assert said.status_code == 413

    def pieces():
        for _ in range(3):
            yield b"x" * (TEXT_BYTES // 2)

    unsaid = client.post(
        "/v1/auth/login", content=pieces(), headers={"content-type": "application/json"}
    )
    assert unsaid.status_code == 413


@pytest.mark.db
def test_a_file_may_still_have_ten_megabytes(owner) -> None:
    case_id = new_case(owner)["caseId"]
    big = b"%PDF-" + b"x" * (10 * 1024 * 1024 - 5)
    answer = owner.post(f"/v1/cases/{case_id}/documents", files={"files": ("a.pdf", big)})
    assert answer.status_code == 207
    assert answer.json()["refused"] == [{"name": "a.pdf", "reason": "corrupted"}]


@pytest.mark.db
def test_no_other_site_can_frame_a_page_and_the_api_pages_are_local_only(
    settings: Settings, migrated_db: Database
) -> None:
    client = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)
    headers = client.get("/health").headers
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert client.get("/openapi.json").status_code == 200
    hosted = create_app(settings.model_copy(update={"environment": "production"}), db=migrated_db)
    there = TestClient(hosted, raise_server_exceptions=False)
    assert there.get("/openapi.json").status_code == there.get("/docs").status_code == 404
    assert "frame-ancestors 'none'" in PAGE_POLICY and "script-src 'self' https" in PAGE_POLICY


@pytest.mark.db
def test_costly_work_has_a_limit_for_each_workspace(owner, monkeypatch) -> None:
    case_id = new_case(owner)["caseId"]
    monkeypatch.setattr(extraction_router, "RUNS_PER_HOUR", 1)
    monkeypatch.setattr(reply_router, "REPLIES_PER_HOUR", 1)
    monkeypatch.setattr(send_flow, "SENDS_PER_HOUR", 1)
    approval = {"selectedContactId": "x", "contentHash": "x", "caseContentVersion": 1}
    for path, body in (
        (f"/v1/cases/{case_id}/extractions", None),
        (f"/v1/cases/{case_id}/replies", {"text": "We received 80."}),
        ("/v1/approvals/none/approve", approval),
    ):
        first = owner.post(path, json=body)
        assert first.status_code != 429, path
        assert owner.post(path, json=body).status_code == 429, path


@pytest.mark.db
def test_a_made_up_reset_link_costs_no_password_check(owner, monkeypatch) -> None:
    def never(password: str) -> str:
        raise AssertionError("hashed for a link nobody was sent")

    monkeypatch.setattr(sec, "hash_password", never)
    body = {"token": "made-up", "newPassword": "a-long-new-password"}  # pragma: allowlist secret
    origin = {"origin": "http://localhost:5173"}
    answer = owner.post("/v1/auth/password-reset/confirm", json=body, headers=origin)
    assert answer.status_code == 422


def test_files_made_to_take_for_ever_do_not() -> None:
    started = time.monotonic()
    assert is_tally(b" " * 10_000_000 + b"x") is False
    assert is_tally(b" <?xml version='1.0'?>  <envelope></envelope>") is True
    title = Word("(" * 1_000_000, 0, 0, 10, 10)
    assert columns_in(((title,),), {"item": ("item",)})[0].name is None
    assert LONGEST_TITLE < 1000
    assert _number([Word("1" + " " * 10_000 + "!", 0, 0, 10, 10)]) == ("", "")
    assert _number([Word("1,250.50 kg", 0, 0, 10, 10)]) == ("1250.50", "kg")
    assert time.monotonic() - started < 5
