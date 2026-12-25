"""Step 5: request id, error envelope, workspace scope, authorize, logging allow-list, health."""

from __future__ import annotations

import io
import json

import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy import create_engine

from app.audit.gate import authorize
from app.audit.recorder import entries_for_test
from app.main import create_app
from app.platform.authz import is_allowed
from app.platform.context import WorkspaceContext
from app.platform.db import Database, ScopedRepository, scoped
from app.platform.errors import AppError, forbidden
from app.platform.logging import ALLOWED_FIELDS, configure_logging, log_event
from app.platform.models import Buyer
from app.settings import Settings
from tests.u1.factories import ctx_for, make_buyer, make_user, make_workspace

pytestmark = pytest.mark.db


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    count: int


@pytest.fixture()
def client(settings: Settings, migrated_db: Database) -> TestClient:
    configure_logging(io.StringIO())
    app = create_app(settings, db=migrated_db)
    router = APIRouter()

    @router.get("/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    @router.get("/app-error")
    def app_error() -> None:
        raise AppError("conflict", "Nope.", {"reason": "because"})

    @router.post("/echo")
    def echo(payload: Payload) -> dict[str, str]:
        return {"name": payload.name}

    app.include_router(router, prefix="/v1")
    return TestClient(app, raise_server_exceptions=False)


def test_scoped_read_of_other_workspace_is_not_found(migrated_db: Database) -> None:
    with migrated_db.begin() as s:
        ws_a, ws_b = make_workspace(s, "A"), make_workspace(s, "B")
        user_a = make_user(s, ws_a)
        buyer_b = make_buyer(s, ws_b)
        buyer_a = make_buyer(s, ws_a)
        repo = scoped(s, ctx_for(ws_a, user_a), Buyer, "buyer_id")
        assert isinstance(repo, ScopedRepository)
        assert repo.get(buyer_b.buyer_id) is None
        with pytest.raises(AppError) as err:
            repo.require(buyer_b.buyer_id)
        assert err.value.code == "not_found" and err.value.status == 404
        assert repo.require(buyer_a.buyer_id).buyer_id == buyer_a.buyer_id
        assert [b.buyer_id for b in repo.list()] == [buyer_a.buyer_id]


def test_request_id_is_generated_echoed_and_validated(client: TestClient) -> None:
    generated = client.get("/health").headers["X-Request-Id"]
    assert len(generated) >= 8
    assert (
        client.get("/health", headers={"X-Request-Id": "abc-12345678"}).headers["X-Request-Id"]
        == "abc-12345678"
    )
    bad = client.get("/health", headers={"X-Request-Id": "<script>"}).headers["X-Request-Id"]
    assert bad != "<script>"


def test_app_error_uses_contract_envelope(client: TestClient) -> None:
    r = client.get("/v1/app-error", headers={"X-Request-Id": "req-12345678"})
    assert r.status_code == 409
    assert r.json() == {
        "error": {
            "code": "conflict",
            "message": "Nope.",
            "requestId": "req-12345678",
            "details": {"reason": "because"},
        }
    }
    assert r.headers["Cache-Control"] == "no-store"
    assert r.headers["X-Content-Type-Options"] == "nosniff"


def test_unexpected_exception_is_generic_500_without_trace(client: TestClient) -> None:
    r = client.get("/v1/boom")
    assert r.status_code == 500
    body = r.text
    assert "secret internal detail" not in body and "Traceback" not in body
    assert r.json()["error"]["code"] == "server_error"
    assert r.json()["error"]["requestId"] == r.headers["X-Request-Id"]


def test_validation_error_names_fields_and_never_echoes_values(client: TestClient) -> None:
    r = client.post("/v1/echo", json={"name": "SUPERSECRETVALUE", "count": "abc", "extra": 1})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_failed"
    assert r.json()["error"]["details"]["fields"] == ["count", "extra"]
    assert "SUPERSECRETVALUE" not in r.text and "abc" not in r.text


def test_unknown_route_is_a_not_found_envelope(client: TestClient) -> None:
    r = client.get("/v1/nothing-here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_health_ok_and_503_when_database_is_down(client: TestClient, settings: Settings) -> None:
    assert client.get("/health").json() == {"status": "ok"}
    dead = Database(
        create_engine("postgresql+psycopg://x:y@127.0.0.1:1/z", connect_args={"connect_timeout": 1})
    )
    down = TestClient(create_app(settings, db=dead), raise_server_exceptions=False)
    r = down.get("/health")
    assert r.status_code == 503 and r.json() == {"status": "unavailable"}


def test_log_lines_hold_only_allow_listed_fields() -> None:
    stream = io.StringIO()
    configure_logging(stream)
    log_event(
        "request_finished",
        request_id="r1",
        route="x",
        status=200,
        quoted_text="MARKER-DOC-TEXT",
        email_body="MARKER-MAIL-BODY",
        authorization="Bearer MARKER",
    )
    line = json.loads(stream.getvalue().strip())
    assert set(line) <= ALLOWED_FIELDS
    assert "MARKER" not in stream.getvalue()


def test_every_request_log_line_is_allow_listed(settings: Settings, migrated_db: Database) -> None:
    stream = io.StringIO()
    configure_logging(stream)
    app = create_app(settings, db=migrated_db)
    TestClient(app).get("/health")
    lines = [json.loads(x) for x in stream.getvalue().splitlines()]
    assert lines and all(set(line) <= ALLOWED_FIELDS for line in lines)
    request_lines = [line for line in lines if line.get("event") == "request_finished"]
    assert request_lines[0]["route"] == "health" and request_lines[0]["status"] == 200


def test_authorize_owner_only_action_refused_and_audited(migrated_db: Database) -> None:
    with migrated_db.begin() as s:
        ws = make_workspace(s)
        exec_user = make_user(s, ws, role="accounts-executive")
        owner = make_user(s, ws)
        ctx_exec, ctx_owner = ctx_for(ws, exec_user), ctx_for(ws, owner)
    assert is_allowed(ctx_owner, "approve-send") and not is_allowed(ctx_exec, "approve-send")
    assert is_allowed(ctx_exec, "create-case")
    authorize(migrated_db, ctx_owner, "approve-send")
    authorize(migrated_db, ctx_exec, "create-case")
    with pytest.raises(AppError) as err:
        authorize(migrated_db, ctx_exec, "approve-send")
    assert err.value.code == "forbidden"
    with migrated_db.begin() as s:
        entries = entries_for_test(s, ws.workspace_id)
    assert [(e.action, e.outcome, e.actor_id) for e in entries] == [
        ("authorization-refused", "refused", exec_user.user_id)
    ]


def test_context_is_a_value_object() -> None:
    ctx = WorkspaceContext("w", "u", "owner", "r")
    assert ctx.is_owner and forbidden("x").details == {"reason": "x"}
