"""Step 20: the implemented API against C1 of contract-summary.md (NFR8.2).

Every route the backend serves must be in C1 with the same success status codes, every C1 operation
the backend does not serve must be on the explicit deferred list (later units), and every error code
the code can send must be one C1 lists.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import create_engine

from app.main import create_app
from app.platform.db import Database
from app.settings import Settings, load_settings
from tests.u1.apihelp import REPO_ROOT
from tests.u1.conftest import make_test_env

CONTRACT = (
    REPO_ROOT
    / "aidlc/spaces/default/intents/261206-dueflow-mvp-plan/inception/contract-design/contract-summary.md"
)
APP_DIR = Path(__file__).resolve().parents[3] / "app"

# C1 operations that belong to later units (U2 to U12); U1 must not serve them yet.
DEFERRED = {
    ("post", "/auth/google"), ("post", "/auth/password-reset"), ("post", "/auth/password-reset/confirm"),
    ("get", "/users"), ("post", "/invites"), ("post", "/invites/{inviteId}/resend"), ("post", "/invites/accept"),
    ("patch", "/users/{userId}"), ("delete", "/users/{userId}"), ("patch", "/contacts/{contactId}"),
    ("delete", "/cases/{caseId}"), ("post", "/cases/{caseId}/actions/{action}"),
    ("patch", "/documents/{documentId}"), ("post", "/cases/{caseId}/buyer-email"),
    ("post", "/cases/{caseId}/values/bulk-confirm"), ("get", "/cases/{caseId}/line-matches"),
    ("put", "/cases/{caseId}/line-matches"), ("post", "/cases/{caseId}/replies"),
    ("get", "/cases/{caseId}/replies/{replyId}"), ("put", "/replies/{replyId}/classification"),
    ("get", "/audit-log"),
}  # fmt: skip
METHODS = ("get", "post", "put", "patch", "delete")


def _norm(path: str) -> str:
    return re.sub(
        r"\{([^}]+)\}", lambda m: "{" + re.sub(r"[^a-z0-9]", "", m.group(1).lower()) + "}", path
    )


def _contract() -> dict[str, Any]:
    text = CONTRACT.read_text(encoding="utf-8")
    block = re.search(r"```yaml\n(openapi: 3\.0\.3.*?)\n```", text, re.S)
    assert block, "C1 OpenAPI block not found in contract-summary.md"
    return yaml.safe_load(block.group(1))  # type: ignore[no-any-return]


def _implemented(settings: Settings) -> dict[str, Any]:
    db = Database(create_engine(settings.database_url.get_secret_value()))
    return create_app(settings, db=db).openapi()


def _operations(doc: dict[str, Any], prefix: str) -> dict[tuple[str, str], dict[str, Any]]:
    ops: dict[tuple[str, str], dict[str, Any]] = {}
    for path, item in doc["paths"].items():
        if not path.startswith(prefix):
            continue
        for method in METHODS:
            if method in item:
                ops[(method, _norm(path[len(prefix) :]))] = item[method]
    return ops


def _success_codes(op: dict[str, Any]) -> set[str]:
    return {str(code) for code in op["responses"] if str(code).startswith("2")}


def test_every_served_route_is_in_the_contract_with_the_same_success_codes(tmp_path: Path) -> None:
    served = _operations(_implemented(load_settings(make_test_env(tmp_path))), "/v1")
    promised = _operations(_contract(), "")
    assert served, "no routes found"
    missing = sorted(set(served) - set(promised))
    assert not missing, f"routes served but not in C1: {missing}"
    for key, op in served.items():
        assert _success_codes(op) == _success_codes(promised[key]), (
            f"success codes differ for {key}"
        )


def test_unserved_contract_operations_are_exactly_the_deferred_list(tmp_path: Path) -> None:
    served = _operations(_implemented(load_settings(make_test_env(tmp_path))), "/v1")
    promised = _operations(_contract(), "")
    unserved = set(promised) - set(served)
    assert unserved == {(m, _norm(p)) for m, p in DEFERRED}


def test_every_error_code_the_code_can_send_is_in_the_contract() -> None:
    enum = set(
        _contract()["components"]["schemas"]["Error"]["properties"]["error"]["properties"]["code"][
            "enum"
        ]
    )
    used: set[str] = set()
    for source in APP_DIR.rglob("*.py"):
        used |= set(re.findall(r'AppError\(\s*"([a-z_]+)"', source.read_text(encoding="utf-8")))
    used |= {"unauthenticated", "forbidden", "not_found", "conflict", "version_conflict", "transition_refused",
             "checks_blocked", "approval_blocked", "validation_failed"}  # helpers in platform/errors.py  # fmt: skip
    assert used - enum == set(), f"error codes not in C1: {used - enum}"


def test_contract_states_enums_match_the_backend() -> None:
    from app.case.transitions import ALL_STATES

    schemas = _contract()["components"]["schemas"]
    assert tuple(schemas["CaseState"]["enum"]) == ALL_STATES
    assert set(schemas["Role"]["enum"]) == {"accounts-executive", "owner"}
