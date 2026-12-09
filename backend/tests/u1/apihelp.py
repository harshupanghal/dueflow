"""Shared helpers for API tests: a signed-in client for a fresh workspace, and synthetic PDFs."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.delivery.mail import FileMailbox
from app.identity import security as sec
from app.main import create_app
from app.platform.db import Database
from app.platform.models import Workspace
from app.settings import Settings
from tests.u1.factories import make_user, make_workspace

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "a long enough password"
REPO_ROOT = Path(__file__).resolve().parents[3]


def _load_fixture_module() -> Any:
    path = REPO_ROOT / "data" / "fixtures" / "u1" / "make_fixtures.py"
    spec = importlib.util.spec_from_file_location("u1_make_fixtures", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_fixtures = _load_fixture_module()
build_pdf = _fixtures.build_pdf
PO_LINES: list[str] = _fixtures.PO_LINES
INVOICE_LINES: list[str] = _fixtures.INVOICE_LINES


def signed_in(
    settings: Settings,
    db: Database,
    tmp_path: Path,
    email: str,
    name: str = "Acme",
    role: str = "owner",
    workspace_id: str | None = None,
    **services: object,
) -> tuple[TestClient, str, Database]:
    """Create a verified user (in a new workspace unless one is given), sign in, return the client."""
    with db.begin() as s:
        ws = s.get(Workspace, workspace_id) if workspace_id else make_workspace(s, name)
        assert ws is not None
        user = make_user(s, ws, email=email, role=role)
        user.password_hash = sec.hash_password(PASSWORD)
        ws_id = ws.workspace_id
    services.setdefault("mail", FileMailbox(tmp_path / "mailbox"))
    client = TestClient(create_app(settings, db=db, **services), raise_server_exceptions=False)
    r = client.post("/v1/auth/login", json={"email": email, "password": PASSWORD}, headers=ORIGIN)
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return client, ws_id, db


def new_case(client: TestClient, po: str = "PO-100") -> dict[str, Any]:
    buyer = client.post("/v1/buyers", json={"name": f"Buyer {po}"}).json()
    return client.post("/v1/cases", json={"buyerId": buyer["buyerId"], "poReference": po}).json()


def recorded_responses() -> dict[str, Any]:
    import json

    return json.loads(
        (REPO_ROOT / "data" / "fixtures" / "u1" / "recorded-extraction.json").read_text()
    )


def extracted_case(
    client: TestClient, db: Database, settings: Settings, *, responses: dict[str, Any] | None = None
) -> dict[str, Any]:
    """A case with the synthetic PO and invoice uploaded and extracted by the recorded provider."""
    from app.extraction.handler import build_handlers
    from app.extraction.provider import RecordedExtractor
    from app.worker import Worker

    client.put("/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v1"})
    case = new_case(client)
    for name, lines, kind in (
        ("po.pdf", PO_LINES, "po"),
        ("invoice.pdf", INVOICE_LINES, "invoice"),
    ):
        r = client.post(
            f"/v1/cases/{case['caseId']}/documents",
            files=[("files", (name, build_pdf(lines), "application/pdf"))],
            data={"documentType": kind},
        )
        assert r.json()["accepted"], r.text
    assert client.post(f"/v1/cases/{case['caseId']}/extractions").status_code == 202
    worker = Worker(
        db, build_handlers(settings, db, RecordedExtractor(responses or recorded_responses())), "t"
    )
    worker.tick()
    worker.drain()
    return case
