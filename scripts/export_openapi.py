"""Writes (or checks) the OpenAPI document generated from the backend routes (NFR8.2).

    backend/.venv/bin/python scripts/export_openapi.py            # write docs/contracts/openapi.json
    backend/.venv/bin/python scripts/export_openapi.py --check    # exit 1 when the file is out of date

The app is built with placeholder settings and a database object that never connects, so the
export needs no running services and reads no secrets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "contracts" / "openapi.json"

sys.path.insert(0, str(ROOT / "backend"))


def build_document() -> str:
    from sqlalchemy import create_engine

    from app.main import create_app
    from app.platform.db import Database
    from app.settings import load_settings

    settings = load_settings(
        {
            "DATABASE_URL": "postgresql+psycopg://placeholder:placeholder@localhost:5433/placeholder",
            "ENVIRONMENT": "local",
            "SESSION_SECRET": "openapi-export-placeholder",
            "FILE_KEY_CURRENT": "k1",
            "FILE_KEY_k1": "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8=",
            "DOCUMENT_ROOT": str(ROOT / "backend" / ".data" / "documents"),
            "MAILBOX_ROOT": str(ROOT / "backend" / ".mailbox"),
        }
    )
    db = Database(create_engine(settings.database_url.get_secret_value()))
    return json.dumps(create_app(settings, db=db).openapi(), indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    document = build_document()
    if "--check" in argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != document:
            print(f"{TARGET} is out of date. Run: backend/.venv/bin/python scripts/export_openapi.py", file=sys.stderr)
            return 1
        print("openapi.json is up to date")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(document, encoding="utf-8")
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
