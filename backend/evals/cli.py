"""CLI entrypoint: ``python -m evals.cli`` (FR14.3, U15).

Needs a real AI provider (``AI_API_KEY``, ``AI_PROVIDER``, ``AI_MODEL``), configured the same way as
the demo (``backend/.env.example``). This is why it is not part of ``scripts/verify.sh`` or the test
suite: ``AI_API_KEY`` is only for the live demo (``AGENTS.md``). Needs a migrated database, exactly
like running the app locally.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app.delivery.mail import FileMailbox
from app.extraction.handler import build_extractor, build_handlers
from app.identity import security as sec
from app.main import create_app
from app.platform.context import new_id
from app.platform.db import Database, create_database
from app.platform.models import AppUser, Workspace
from app.settings import Settings, load_settings
from evals.packs import DEFAULT_PACKS_DIR, load_packs
from evals.report import build_report, render_markdown
from evals.run import run_pack
from evals.score import score_pack

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "evaluation harness password, not a real account"  # noqa: S105 - not a secret


def _owner_client(settings: Settings, db: Database, mail: FileMailbox) -> TestClient:
    """A workspace made only for this run, with AI processing already on."""
    now = datetime.now(UTC)
    with db.begin() as session:
        ws = Workspace(
            workspace_id=new_id(),
            name="Evaluation harness",
            created_at=now,
            ai_processing_enabled=True,
            ai_consent_notice_version="eval-harness",
            ai_consent_at=now,
        )
        session.add(ws)
        session.flush()
        user = AppUser(
            user_id=new_id(),
            workspace_id=ws.workspace_id,
            email=f"eval-{new_id()[:8]}@example.test",
            role="owner",
            status="active",
            sign_in_methods=["password"],
            password_hash=sec.hash_password(PASSWORD),
            email_verified_at=now,
            created_at=now,
        )
        session.add(user)
        session.flush()
        email = user.email
    client = TestClient(create_app(settings, db=db, mail=mail), raise_server_exceptions=False)
    r = client.post("/v1/auth/login", json={"email": email, "password": PASSWORD}, headers=ORIGIN)
    if r.status_code != 200:
        raise RuntimeError(f"could not sign in the evaluation workspace: {r.text}")
    client.headers["X-CSRF-Token"] = r.json()["csrfToken"]
    return client


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the golden fixture packs through the real app and report NFR4 metrics."
    )
    parser.add_argument("--packs-dir", type=Path, default=DEFAULT_PACKS_DIR)
    parser.add_argument(
        "--out", type=Path, default=None, help="also write the markdown report here"
    )
    args = parser.parse_args(argv)

    settings = load_settings()
    if settings.ai_api_key is None:
        print(
            "The evaluation harness needs a real AI provider: set AI_API_KEY (and AI_PROVIDER, "
            "AI_MODEL) the same way backend/.env configures the demo. See docs/STATUS.md.",
            file=sys.stderr,
        )
        return 2

    db = create_database(settings)
    mail = FileMailbox(settings.mailbox_root / "eval-harness")
    client = _owner_client(settings, db, mail)
    handlers = build_handlers(settings, db, build_extractor(settings))

    scores = []
    for pack in load_packs(args.packs_dir):
        print(f"running {pack.pack_id} ...", file=sys.stderr)
        run = run_pack(client, db, handlers, pack)
        scores.append(score_pack(pack, run))

    text = render_markdown(build_report(scores))
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
