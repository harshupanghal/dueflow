"""Serving the built frontend from the same origin as the API, in a production image (NFR9.3).

``scripts/demo.sh`` and every other test never build ``frontend/dist``, so this is the only place
that behaviour is exercised; it is off by default (confirmed here) and on only when that directory
exists.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import create_app
from app.platform.db import Database
from app.settings import Settings

pytestmark = pytest.mark.db


def test_no_frontend_build_means_no_static_routes(
    settings: Settings, migrated_db: Database
) -> None:
    client = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)
    assert client.get("/").status_code == 404
    assert client.get("/cases/123").status_code == 404


def test_a_built_frontend_is_served_from_the_same_origin(
    settings: Settings, migrated_db: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>the app shell</html>")
    (dist / "assets" / "index.js").write_text("console.log('app')")
    monkeypatch.setattr(main_module, "FRONTEND_DIST", dist)

    client = TestClient(create_app(settings, db=migrated_db), raise_server_exceptions=False)

    root = client.get("/")
    assert root.status_code == 200 and "app shell" in root.text
    assert root.headers["content-security-policy"] == main_module.PAGE_POLICY

    deep_link = client.get("/cases/123")  # a client-side route: the SPA's own router handles it
    assert deep_link.status_code == 200 and "app shell" in deep_link.text

    asset = client.get("/assets/index.js")
    assert asset.status_code == 200 and "console.log" in asset.text

    unknown_api_path = client.get("/v1/not-a-real-endpoint")
    assert unknown_api_path.status_code == 404  # the SPA shell must never mask a real API 404

    health = client.get("/health")
    assert health.status_code == 200
