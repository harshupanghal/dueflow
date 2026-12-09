"""Step 24: the tenant isolation matrix (NFR1.4) and the volume checks (NFR5.5).

The matrix sends one request per route that takes an id, as a user of workspace B against records of
workspace A, and expects 404 for each. The reduced volume test runs by default; the full volume
(10 workspaces of 200 cases) runs with ``-m volume``.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import AppUser, Workspace
from app.settings import Settings
from tests.u1.apihelp import extracted_case, signed_in
from tests.u1.factories import ctx_for, make_buyer, make_case, make_workspace

pytestmark = pytest.mark.db


def p95(samples: list[float]) -> float:
    ordered = sorted(samples)
    return ordered[max(0, int(len(ordered) * 0.95 + 0.999999) - 1)]


def test_isolation_matrix_every_id_route_answers_404_across_workspaces(
    settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    a, _, db = signed_in(settings, migrated_db, tmp_path, "a@acme.example.test", "A")
    b, _, _ = signed_in(settings, db, tmp_path, "b@globex.example.test", "B")
    case = extracted_case(a, db, settings)
    cid = case["caseId"]
    for key in ("po.line.L1.quantity", "invoice.line.L1.quantity"):
        a.put(f"/v1/cases/{cid}/values/{key}", json={"action": "confirm", "valueVersion": 1})
    a.post(f"/v1/cases/{cid}/checks")
    contact = a.post(
        f"/v1/buyers/{case['buyerId']}/contacts",
        json={"name": "Ana", "email": "ana@globex.example.test"},
    ).json()
    exc = a.get(f"/v1/cases/{cid}/exceptions").json()["items"][0]["exceptionId"]
    draft = a.post(
        f"/v1/cases/{cid}/drafts",
        json={"exceptionIds": [exc], "proposedContactId": contact["contactId"]},
    ).json()
    approval = a.post(f"/v1/drafts/{draft['draftId']}/approval-requests").json()
    doc_id = a.get(f"/v1/cases/{cid}/documents").json()["items"][0]["documentId"]
    job_id = a.post(f"/v1/cases/{cid}/extractions").json().get("jobId", "unused")
    aid = approval["approvalId"]
    approve_body = {
        "selectedContactId": contact["contactId"],
        "contentHash": "0" * 64,
        "caseContentVersion": 1,
    }
    matrix = [
        ("get", f"/v1/cases/{cid}", None),
        ("get", f"/v1/cases/{cid}/timeline", None),
        ("get", f"/v1/cases/{cid}/documents", None),
        ("post", f"/v1/cases/{cid}/documents", None),
        ("get", f"/v1/documents/{doc_id}", None),
        ("post", f"/v1/cases/{cid}/extractions", None),
        ("get", f"/v1/jobs/{job_id}", None),
        ("get", f"/v1/cases/{cid}/values", None),
        (
            "put",
            f"/v1/cases/{cid}/values/po.line.L1.quantity",
            {"action": "confirm", "valueVersion": 1},
        ),
        ("post", f"/v1/cases/{cid}/checks", None),
        ("get", f"/v1/cases/{cid}/checks", None),
        ("get", f"/v1/cases/{cid}/exceptions", None),
        ("get", f"/v1/cases/{cid}/drafts", None),
        ("post", f"/v1/cases/{cid}/drafts", {"exceptionIds": [exc]}),
        ("put", f"/v1/drafts/{draft['draftId']}", {"subject": "s", "body": "b", "draftVersion": 1}),
        ("post", f"/v1/drafts/{draft['draftId']}/approval-requests", None),
        ("get", f"/v1/approvals/{aid}", None),
        ("post", f"/v1/approvals/{aid}/approve", approve_body),
        ("post", f"/v1/approvals/{aid}/reject", {"reason": "x"}),
        (
            "post",
            f"/v1/buyers/{case['buyerId']}/contacts",
            {"name": "X", "email": "x@y.example.test"},
        ),
        ("post", "/v1/cases", {"buyerId": case["buyerId"], "poReference": "P"}),
    ]
    for method, path, body in matrix:
        kwargs = {} if body is None else {"json": body}
        headers = {"Idempotency-Key": "k"} if path.endswith("/approve") else {}
        if path.endswith("/documents") and method == "post":
            kwargs = {
                "files": [("files", ("x.pdf", b"x", "application/pdf"))],
                "data": {"documentType": "po"},
            }
        response = getattr(b, method)(path, headers=headers, **kwargs)
        assert response.status_code == 404, f"{method.upper()} {path} gave {response.status_code}"
    assert b.get("/v1/cases").json()["items"] == [] and b.get("/v1/buyers").json()["items"] == []
    assert b.get("/v1/approvals").json()["items"] == []


def seed_volume(db: Database, workspaces: int, cases: int) -> tuple[str, str]:
    """Bulk rows through the ORM; returns the workspace id and an existing case id of workspace 0."""
    first_ws, first_case = "", ""
    with db.begin() as s:
        for w in range(workspaces):
            ws = make_workspace(s, f"Volume {w}")
            buyer = make_buyer(s, ws, f"Buyer {w}")
            from tests.u1.factories import make_user

            user = make_user(s, ws, email=f"vol{w}@acme.example.test")
            for n in range(cases):
                case = make_case(
                    s, ws, buyer, user, number=f"C-{n + 1:04d}", po_reference=f"PO-{n:04d}"
                )
                if w == 0 and n == 0:
                    first_ws, first_case = ws.workspace_id, case.case_id
    return first_ws, first_case


def measure(client, paths: list[str], runs: int = 20) -> float:
    durations: list[float] = []
    for i in range(runs):
        started = time.perf_counter()
        assert client.get(paths[i % len(paths)]).status_code == 200
        durations.append(time.perf_counter() - started)
    return p95(durations)


def run_volume(
    settings: Settings, db: Database, tmp_path: Path, workspaces: int, cases: int
) -> None:
    with db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    seed_volume(db, workspaces, cases)
    with db.begin() as s:
        ws_id = s.execute(
            select(Workspace.workspace_id).where(Workspace.name == "Volume 0")
        ).scalar_one()
        user = s.execute(select(AppUser).where(AppUser.workspace_id == ws_id)).scalar_one()
        case_id = s.execute(
            text('select case_id from "case" where workspace_id = :w limit 1'), {"w": ws_id}
        ).scalar_one()
        _ = ctx_for, utc_now
    from fastapi.testclient import TestClient

    from app.identity import security as sec
    from app.main import create_app
    from tests.u1.apihelp import ORIGIN, PASSWORD

    with db.begin() as s:
        s.get(AppUser, user.user_id).password_hash = sec.hash_password(PASSWORD)
    client = TestClient(create_app(settings, db=db), raise_server_exceptions=False)
    r = client.post(
        "/v1/auth/login", json={"email": user.email, "password": PASSWORD}, headers=ORIGIN
    )
    assert r.status_code == 200
    assert len(client.get("/v1/cases").json()["items"]) == min(cases, 25)
    assert len(client.get("/v1/cases", params={"q": "PO-0001"}).json()["items"]) >= 1
    assert measure(client, [f"/v1/cases/{case_id}"]) < 0.5
    assert measure(client, ["/v1/cases", "/v1/cases?state=new", "/v1/cases?q=PO-00"]) < 0.5
    assert measure(client, ["/v1/buyers"]) < 0.5


def test_reduced_volume_two_workspaces_of_thirty_cases(
    settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    run_volume(settings, migrated_db, tmp_path, workspaces=2, cases=30)


@pytest.mark.volume
def test_full_volume_ten_workspaces_of_two_hundred_cases(
    settings: Settings, migrated_db: Database, tmp_path: Path
) -> None:
    run_volume(settings, migrated_db, tmp_path, workspaces=10, cases=200)
