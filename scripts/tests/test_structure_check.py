"""Tests for scripts/structure_check.py. Each test builds a small synthetic tree in tmp_path.

Run: backend/.venv/bin/python -m pytest scripts/tests -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import structure_check as sc  # noqa: E402

REPO = Path(__file__).resolve().parents[2]


def lines(n: int) -> str:
    return "\n".join(f"x{i} = {i}" for i in range(n)) + "\n"


def tsx(n: int) -> str:
    return "\n".join(f"// line {i}" for i in range(n)) + "\n"


def tree(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def run(root: Path, *extra: str) -> int:
    return sc.main(["--root", str(root), *extra])


def baseline(root: Path) -> None:
    assert run(root, "--write-baseline") == 0


def add_exception(root: Path, **entry: str) -> None:
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "structure-exceptions.json").write_text(json.dumps({"exceptions": [entry]}))


def new_violations(root: Path) -> list[str]:
    current = sc.measure(root)
    base = json.loads((root / "scripts" / "structure-baseline.json").read_text())
    return [v.text() for v in sc.compare(current, base, [])["new"]]


# ------------------------------------------------------------------ file size


@pytest.mark.parametrize(
    ("path", "ok", "over"),
    [
        ("frontend/src/pages/CasesPage.tsx", 120, 121),
        ("frontend/src/features/cases/CaseList.tsx", 200, 201),
        ("frontend/src/api/usePolling.ts", 300, 301),
        ("backend/app/case/service.py", 300, 301),
    ],
)
def test_size_limits_by_kind_of_file(tmp_path: Path, path: str, ok: int, over: int) -> None:
    text = tsx if path.endswith("x") else lines
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {path: text(ok)})
    assert run(tmp_path) == 0, "exactly at the limit passes"
    tree(tmp_path, {path: text(over)})
    assert run(tmp_path) == 1
    assert any(f"{over} lines" in v for v in new_violations(tmp_path))


@pytest.mark.parametrize(
    "path",
    [
        "frontend/src/features/cases/CaseList.test.tsx",
        "frontend/src/features/cases/CaseList.u12.test.tsx",
        "frontend/src/test/mockApi.ts",
        "frontend/src/api/schema.ts",
        "backend/app/migrations/versions/0002_big.py",
        "backend/app/case/test_helpers.py",
    ],
)
def test_tests_migrations_and_generated_files_are_exempt(tmp_path: Path, path: str) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {path: lines(900)})
    assert run(tmp_path) == 0


def test_existing_violation_is_baselined_but_a_modified_file_must_comply(tmp_path: Path) -> None:
    big = "backend/app/platform/models.py"
    tree(tmp_path, {big: lines(500)})
    baseline(tree(tmp_path, {}))
    assert run(tmp_path) == 0, "unchanged debt is accepted"
    tree(tmp_path, {big: lines(500) + "extra = 1\n"})
    assert run(tmp_path) == 1, "a modified file must comply, even by one line"
    assert any("modified since the baseline" in v for v in new_violations(tmp_path))
    tree(tmp_path, {big: lines(250)})
    assert run(tmp_path) == 0, "bringing it within the limit passes"


def test_a_new_oversize_file_fails_even_when_other_debt_exists(tmp_path: Path) -> None:
    tree(tmp_path, {"backend/app/platform/models.py": lines(500)})
    baseline(tmp_path)
    tree(tmp_path, {"backend/app/case/new_module.py": lines(400)})
    assert run(tmp_path) == 1
    assert any("new over-limit file" in v for v in new_violations(tmp_path))


def test_approved_exception_allows_a_modified_file(tmp_path: Path) -> None:
    big = "backend/app/platform/models.py"
    tree(tmp_path, {big: lines(500)})
    baseline(tmp_path)
    tree(tmp_path, {big: lines(520)})
    assert run(tmp_path) == 1
    add_exception(tmp_path, rule="size", path=big, reason="adds one ORM class", approvedBy="owner")
    assert run(tmp_path) == 0


@pytest.mark.parametrize("missing", ["reason", "approvedBy"])
def test_an_exception_without_reason_or_approver_is_invalid(tmp_path: Path, missing: str) -> None:
    entry = {"rule": "size", "path": "backend/app/x.py", "reason": "r", "approvedBy": "a"}
    entry.pop(missing)
    baseline(tmp_path)
    add_exception(tmp_path, **entry)
    assert run(tmp_path) == 2


def test_stale_baseline_entries_are_reported_not_failed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    big = "backend/app/platform/models.py"
    baseline(tree(tmp_path, {big: lines(500)}))
    tree(tmp_path, {big: lines(10)})
    assert run(tmp_path) == 0
    assert "stale baseline entry" in capsys.readouterr().out


# ------------------------------------------------------------------ backend boundaries


def test_platform_must_not_import_a_domain_package(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {"backend/app/platform/db.py": "import os\n"}))
    tree(tmp_path, {"backend/app/platform/deps.py": "from app.case.service import get_case\n"})
    assert run(tmp_path) == 1
    assert any("platform-imports-domain" in v for v in new_violations(tmp_path))


def test_platform_may_import_settings_and_itself(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(
        tmp_path,
        {
            "backend/app/platform/deps.py": "from app.settings import Settings\nfrom app.platform.db import X\n"
        },
    )
    assert run(tmp_path) == 0


def test_router_must_not_touch_persistence(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"backend/app/rules/router.py": "from sqlalchemy import select\n"})
    assert run(tmp_path) == 1
    tree(tmp_path, {"backend/app/rules/router.py": "from app.platform.models import CheckResult\n"})
    assert run(tmp_path) == 1
    tree(tmp_path, {"backend/app/rules/router.py": "from app.rules.check_run import run_checks\n"})
    assert run(tmp_path) == 0


def test_a_service_may_use_sqlalchemy(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"backend/app/rules/service.py": "from sqlalchemy import select\n"})
    assert run(tmp_path) == 0


@pytest.mark.parametrize(
    "forbidden", ["sqlalchemy", "fastapi", "app.platform.db", "app.platform.models"]
)
def test_policy_and_transitions_stay_pure(tmp_path: Path, forbidden: str) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"backend/app/case/policy.py": f"import {forbidden}\n"})
    assert run(tmp_path) == 1
    tree(tmp_path, {"backend/app/case/policy.py": "from __future__ import annotations\n"})
    tree(tmp_path, {"backend/app/case/transitions.py": f"from {forbidden} import x\n"})
    assert run(tmp_path) == 1


def test_a_new_package_cycle_is_refused_but_a_baselined_one_is_not(tmp_path: Path) -> None:
    tree(
        tmp_path,
        {
            "backend/app/a/s.py": "from app.b import s\n",
            "backend/app/b/s.py": "from app.a import s\n",
        },
    )
    baseline(tmp_path)
    assert run(tmp_path) == 0, "an existing cycle is accepted as debt"
    tree(
        tmp_path,
        {
            "backend/app/c/s.py": "from app.a import s\n",
            "backend/app/a/t.py": "from app.c import s\n",
        },
    )
    assert run(tmp_path) == 1
    assert any("package-cycle" in v for v in new_violations(tmp_path))


def test_one_way_dependencies_are_fine(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"backend/app/a/s.py": "from app.b import s\n", "backend/app/b/s.py": "x = 1\n"})
    assert run(tmp_path) == 0


def test_lazy_imports_count_as_dependencies(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(
        tmp_path,
        {
            "backend/app/a/s.py": "def f():\n    from app.b import s\n",
            "backend/app/b/s.py": "def g():\n    from app.a import s\n",
        },
    )
    assert run(tmp_path) == 1


# ------------------------------------------------------------------ frontend boundaries


@pytest.mark.parametrize(
    ("path", "imp"),
    [
        ("frontend/src/components/StatusChip.tsx", "import { X } from '../features/cases/X'"),
        ("frontend/src/components/StatusChip.tsx", "import { P } from '../pages/CasesPage'"),
        ("frontend/src/api/client.ts", "import { L } from '../layouts/AppShell'"),
        ("frontend/src/theme/index.ts", "import { C } from '../components/C'"),
    ],
)
def test_lower_layers_never_import_upper_layers(tmp_path: Path, path: str, imp: str) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {path: imp + "\n"})
    assert run(tmp_path) == 1
    assert any("ui-layer-direction" in v for v in new_violations(tmp_path))


def test_a_feature_may_use_components_and_api_but_not_another_feature(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(
        tmp_path,
        {
            "frontend/src/features/cases/List.tsx": (
                "import { S } from '../../components/S'\nimport { a } from '../../api/client'\n"
            )
        },
    )
    assert run(tmp_path) == 0
    tree(tmp_path, {"frontend/src/features/cases/List.tsx": "import { T } from '../timeline/T'\n"})
    assert run(tmp_path) == 1
    assert any("ui-cross-feature" in v for v in new_violations(tmp_path))
    tree(tmp_path, {"frontend/src/features/cases/List.tsx": "import { T } from './Row'\n"})
    assert run(tmp_path) == 0, "files in the same feature may import each other"


def test_only_the_api_client_may_call_fetch(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {"frontend/src/api/client.ts": "await fetch(path)\n"}))
    assert run(tmp_path) == 0
    tree(tmp_path, {"frontend/src/features/cases/List.tsx": "const r = await fetch('/v1/cases')\n"})
    assert run(tmp_path) == 1
    assert any("ui-direct-fetch" in v for v in new_violations(tmp_path))


def test_inline_styles_and_role_checks_are_baselined_until_the_file_is_modified(
    tmp_path: Path,
) -> None:
    page = "frontend/src/panels/ApprovalPanel.tsx"
    original = "<div style={{ color: 'red' }} />\nif (me.role === 'owner') {}\n"
    tree(tmp_path, {page: original})
    baseline(tmp_path)
    assert run(tmp_path) == 0, "existing use is accepted while the file is unchanged"
    tree(tmp_path, {page: original + "<p>unrelated edit</p>\n"})
    assert run(tmp_path) == 1, "a modified file must comply, even if nothing was added"
    found = new_violations(tmp_path)
    assert any("ui-inline-style" in v for v in found) and any("ui-role-check" in v for v in found)
    tree(tmp_path, {page: "<div />\n"})
    assert run(tmp_path) == 0, "removing them is always fine"


def test_new_files_with_inline_styles_or_role_checks_fail(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"frontend/src/features/cases/List.tsx": "<p style={{ a: 1 }} />\n"})
    assert run(tmp_path) == 1
    tree(tmp_path, {"frontend/src/features/cases/List.tsx": "const x = me.role === 'owner'\n"})
    assert run(tmp_path) == 1


def test_a_modified_file_must_fix_its_boundary_violations_too(tmp_path: Path) -> None:
    deps = "backend/app/platform/deps.py"
    tree(tmp_path, {deps: "from app.delivery.mail import MailProvider\n"})
    baseline(tmp_path)
    assert run(tmp_path) == 0
    tree(tmp_path, {deps: "from app.delivery.mail import MailProvider\nx = 1\n"})
    assert run(tmp_path) == 1
    assert any("file modified since the baseline" in v for v in new_violations(tmp_path))
    add_exception(
        tmp_path,
        rule="platform-imports-domain",
        path=deps,
        reason="move planned in U10",
        approvedBy="owner",
    )
    assert run(tmp_path) == 0


def test_session_code_in_api_may_read_the_role(tmp_path: Path) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"frontend/src/api/session.tsx": "const isOwner = me.role === 'owner'\n"})
    assert run(tmp_path) == 0


# ------------------------------------------------------------------ command line


def test_missing_baseline_is_a_usage_error(tmp_path: Path) -> None:
    assert run(tmp_path) == 2


def test_json_output_lists_new_violations(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    baseline(tree(tmp_path, {}))
    tree(tmp_path, {"backend/app/case/big.py": lines(400)})
    capsys.readouterr()
    assert run(tmp_path, "--json") == 1
    report = json.loads(capsys.readouterr().out)
    assert len(report["new"]) == 1 and report["new"][0].startswith("[size] backend/app/case/big.py")


def test_the_real_repository_has_no_new_violations() -> None:
    assert run(REPO) == 0, "run python3 scripts/structure_check.py to see them"
