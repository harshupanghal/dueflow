"""Step 12: buyers, contacts and cases through the API on the real database."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from app.case import directory
from app.delivery.mail import FileMailbox
from app.main import create_app
from app.platform.db import Database
from app.platform.models import AppUser, Case, Workspace
from app.settings import Settings
from tests.u1.factories import ctx_for, make_buyer, make_case, make_user, make_workspace

pytestmark = pytest.mark.db


def signed_in(settings: Settings, db: Database, tmp_path: Path, email: str, name: str = "Acme"):
    """A client for a fresh, verified workspace (users created by the real routes would need mail)."""
    from app.identity import security as sec
    from app.platform.context import utc_now

    with db.begin() as s:
        ws = make_workspace(s, name)
        user = make_user(s, ws, email=email)
        user.password_hash = sec.hash_password("a long enough password")
        ws_id = ws.workspace_id
    app = create_app(settings, db=db, mail=FileMailbox(tmp_path / "mailbox"))
    client = TestClient(app, raise_server_exceptions=False)
    r = client.post(
        "/v1/auth/login",
        json={"email": email, "password": "a long enough password"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    _ = utc_now
    return client, ws_id


@pytest.fixture()
def api(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    return signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test"), migrated_db


def test_create_buyer_contact_and_list(api) -> None:
    (client, _), _ = api
    b = client.post("/v1/buyers", json={"name": "  Globex Ltd "})
    assert b.status_code == 201 and b.json()["name"] == "Globex Ltd" and b.json()["contacts"] == []
    c = client.post(
        f"/v1/buyers/{b.json()['buyerId']}/contacts",
        json={"name": "Ana", "email": " Ana@Globex.Example.Test "},
    )
    assert c.status_code == 201 and c.json()["email"] == "ana@globex.example.test"
    listed = client.get("/v1/buyers").json()["items"]
    assert listed[0]["contacts"][0]["name"] == "Ana"


def test_duplicate_buyer_and_contact_are_409(api) -> None:
    (client, _), _ = api
    buyer = client.post("/v1/buyers", json={"name": "Globex"}).json()
    assert client.post("/v1/buyers", json={"name": "GLOBEX"}).status_code == 409
    url = f"/v1/buyers/{buyer['buyerId']}/contacts"
    assert client.post(url, json={"name": "A", "email": "a@g.example.test"}).status_code == 201
    dup = client.post(url, json={"name": "B", "email": "A@G.example.test"})
    assert dup.status_code == 409 and dup.json()["error"]["details"]["reason"] == "contact_exists"


@pytest.mark.parametrize(
    ("path", "body", "field"),
    [
        ("/v1/buyers", {"name": "  "}, "name"),
        ("/v1/buyers/X/contacts", {"name": "A", "email": "nope"}, None),
    ],
)
def test_validation(api, path, body, field) -> None:
    (client, _), _ = api
    if field is None:
        buyer = client.post("/v1/buyers", json={"name": "V"}).json()
        path = f"/v1/buyers/{buyer['buyerId']}/contacts"
        field = "email"
    r = client.post(path, json=body)
    assert r.status_code == 422 and r.json()["error"]["details"]["fields"] == [field]


def test_other_workspace_buyer_is_404(api, settings, migrated_db, tmp_path) -> None:
    (client, _), db = api
    other, _ = signed_in(settings, db, tmp_path, "other@globex.example.test", "Other")
    theirs = other.post("/v1/buyers", json={"name": "Theirs"}).json()
    assert (
        client.post(
            "/v1/cases", json={"buyerId": theirs["buyerId"], "poReference": "PO-1"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/v1/buyers/{theirs['buyerId']}/contacts",
            json={"name": "x", "email": "x@y.example.test"},
        ).status_code
        == 404
    )
    assert client.get("/v1/buyers").json()["items"] == []


def test_create_case_numbers_and_detail(api) -> None:
    (client, _), _ = api
    buyer = client.post("/v1/buyers", json={"name": "G"}).json()
    first = client.post(
        "/v1/cases",
        json={"buyerId": buyer["buyerId"], "poReference": " PO-100 ", "invoiceNumber": "INV-9"},
    )
    second = client.post(
        "/v1/cases",
        json={"buyerId": buyer["buyerId"], "poReference": "PO-101", "invoiceNumber": "  "},
    )
    assert first.status_code == second.status_code == 201
    assert (first.json()["caseNumber"], second.json()["caseNumber"]) == ("C-0001", "C-0002")
    assert first.json()["state"] == "new" and first.json()["poReference"] == "PO-100"
    assert "invoiceNumber" not in second.json()  # C1: absent, not null
    detail = client.get(f"/v1/cases/{first.json()['caseId']}").json()
    assert (
        detail["contentVersion"] == 0 and detail["version"] == 1 and detail["sendMarker"] == "none"
    )
    assert detail["documents"] == [] and detail["timeline"][0]["kind"] == "case-created"
    assert (
        "upload-documents" in detail["allowedActions"] and "approve" not in detail["allowedActions"]
    )
    assert (
        client.get(f"/v1/cases/{first.json()['caseId']}/timeline").json()["items"][0]["kind"]
        == "case-created"
    )


@pytest.mark.parametrize(
    "body", [{"poReference": " "}, {"poReference": "P", "invoiceNumber": "x" * 61}]
)
def test_case_validation(api, body) -> None:
    (client, _), _ = api
    buyer = client.post("/v1/buyers", json={"name": "G"}).json()
    assert client.post("/v1/cases", json={"buyerId": buyer["buyerId"], **body}).status_code == 422


def test_unknown_case_is_404_and_extra_fields_422(api) -> None:
    (client, _), _ = api
    assert client.get("/v1/cases/nope").status_code == 404
    assert client.get("/v1/cases/nope/timeline").status_code == 404
    assert client.post("/v1/buyers", json={"name": "A", "x": 1}).status_code == 422


def test_case_number_sequence_under_two_concurrent_creates(api) -> None:
    (_, ws_id), db = api
    with db.begin() as s:
        ws = s.get(Workspace, ws_id)
        user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalar_one()
        buyer_id = make_buyer(s, ws).buyer_id
        ctx = ctx_for(ws, user)
    barrier = threading.Barrier(2, timeout=10)
    numbers: list[str] = []

    def work() -> None:
        with db.begin() as s:
            barrier.wait()
            numbers.append(directory.create_case(s, ctx, buyer_id, "PO-C", None).case_number)

    threads = [threading.Thread(target=work) for _ in range(2)]
    [t.start() for t in threads]
    [t.join(timeout=20) for t in threads]
    assert sorted(numbers) == ["C-0001", "C-0002"]


def test_list_filters_search_and_paging(api) -> None:
    (client, ws_id), db = api
    b1 = client.post("/v1/buyers", json={"name": "One"}).json()["buyerId"]
    b2 = client.post("/v1/buyers", json={"name": "Two"}).json()["buyerId"]
    for i in range(27):
        client.post(
            "/v1/cases",
            json={
                "buyerId": b1 if i < 26 else b2,
                "poReference": f"PO-{i:03d}",
                "invoiceNumber": f"INV-{i}",
            },
        )
    page1 = client.get("/v1/cases").json()
    assert len(page1["items"]) == 25 and page1["nextCursor"]
    page2 = client.get("/v1/cases", params={"cursor": page1["nextCursor"]}).json()
    assert len(page2["items"]) == 2 and page2["nextCursor"] is None
    seen = {c["caseId"] for c in page1["items"]} | {c["caseId"] for c in page2["items"]}
    assert len(seen) == 27
    assert len(client.get("/v1/cases", params={"buyerId": b2}).json()["items"]) == 1
    assert len(client.get("/v1/cases", params={"state": "new"}).json()["items"]) == 25
    assert [
        c["poReference"] for c in client.get("/v1/cases", params={"q": "po-005"}).json()["items"]
    ] == ["PO-005"]
    assert client.get("/v1/cases", params={"q": "%"}).json()["items"] == []  # wildcards are literal
    assert client.get("/v1/cases", params={"cursor": "garbage"}).status_code == 422
    assert client.get("/v1/cases", params={"state": "closed"}).json()["items"] == []


def test_list_never_shows_another_workspace(api, settings, migrated_db, tmp_path) -> None:
    (client, _), db = api
    other, _ = signed_in(settings, db, tmp_path, "o2@globex.example.test", "Other2")
    ob = other.post("/v1/buyers", json={"name": "B"}).json()["buyerId"]
    other.post("/v1/cases", json={"buyerId": ob, "poReference": "SECRET"})
    assert client.get("/v1/cases").json()["items"] == []


@pytest.mark.parametrize(
    ("state", "marker", "role", "expected", "absent"),
    [
        ("awaiting-approval", "none", "owner", ["approve", "reject-approval"], []),
        ("awaiting-approval", "none", "accounts-executive", ["view-approval"], ["approve"]),
        ("awaiting-approval", "pending", "owner", ["view-approval"], ["approve"]),
        ("checks-complete", "none", "owner", ["create-draft", "request-approval"], ["approve"]),
        ("closed", "none", "owner", ["reopen", "delete"], ["upload-documents"]),
        ("closed", "none", "accounts-executive", [], ["reopen", "delete"]),
    ],
)
def test_allowed_actions(state, marker, role, expected, absent) -> None:
    case = Case(state=state, send_marker=marker, deletion_status="none")
    actions = directory.allowed_actions(case, role)
    assert all(a in actions for a in expected) and not any(a in actions for a in absent)
    if state == "closed" and role != "owner":
        assert actions == []


def test_make_case_helper_still_matches_directory_view(api) -> None:
    (_, ws_id), db = api
    with db.begin() as s:
        ws = s.get(Workspace, ws_id)
        user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalar_one()
        case = make_case(s, ws, make_buyer(s, ws), user)
        view = directory.case_view(case, "owner")
        assert view["caseNumber"] == case.case_number and view["deleteOn"] is None
