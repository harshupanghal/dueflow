#!/usr/bin/env python3
"""Structure check: file-size limits and layer boundaries, with existing debt baselined.

Run from the repository root:

    python3 scripts/structure_check.py                 report; exit 1 on any NEW violation
    python3 scripts/structure_check.py --write-baseline   record today's violations as accepted debt
    python3 scripts/structure_check.py --json          machine-readable report

What is checked (rule ids are used in the baseline and in exceptions):

  size                    pages 120 lines, other UI components 200, every other source file 300.
                          Tests, migrations and generated files are exempt.
  platform-imports-domain backend/app/platform must not import a domain package.
  package-cycle           domain packages must not form an import cycle.
  router-persistence      a router.py must not import sqlalchemy or the ORM models.
  pure-module-imports     policy.py and transitions.py stay free of web and database imports.
  ui-layer-direction      components/ and api/ and theme/ never import features, pages or layouts.
  ui-cross-feature        one feature never imports another; shared code goes to components/ or api/.
  ui-direct-fetch         only api/client.ts calls fetch().
  ui-inline-style         no new style={{...}} blocks (use the theme).
  ui-role-check           no new role or isOwner checks in the UI (use allowedActions / useCan).

Existing violations live in scripts/structure-baseline.json. A baselined file passes only while its
content is unchanged: a NEW file, or a file MODIFIED since the baseline, must comply, unless an entry
in scripts/structure-exceptions.json names the rule and path with a reason and an approver.
Pure standard library. Reads files only; writes only with --write-baseline.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PAGE_LIMIT = 120
COMPONENT_LIMIT = 200
OTHER_LIMIT = 300

BACKEND_ROOTS = ("backend/app", "backend/fixture_checks", "backend/evals")
FRONTEND_ROOT = "frontend/src"
COMPOSITION_MODULES = {"main", "routers_registry", "services", "settings"}
PURE_FILES = {"policy.py", "transitions.py"}
FORBIDDEN_IN_PURE = ("sqlalchemy", "fastapi", "app.platform.db", "app.platform.models")
UI_LOWER_LAYERS = ("components", "api", "theme")
UI_UPPER_LAYERS = ("features", "pages", "layouts", "routes")

IMPORT_RE = re.compile(r"""(?:from|import)\s*\(?\s*['"]([^'"]+)['"]""")
INLINE_STYLE_RE = re.compile(r"style=\{\{")
ROLE_CHECK_RE = re.compile(r"\.role\s*===|isOwner|===\s*['\"]owner['\"]")
FETCH_RE = re.compile(r"(?<![\w.])fetch\(")


@dataclass(frozen=True)
class Violation:
    rule: str
    path: str
    detail: str

    def key(self) -> tuple[str, str, str]:
        return (self.rule, self.path, self.detail)

    def text(self) -> str:
        return f"[{self.rule}] {self.path}: {self.detail}"


# ---------------------------------------------------------------- file discovery


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def is_exempt(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if any(p in ("tests", "test", "migrations", "__pycache__", "node_modules") for p in parts):
        return True
    if name.startswith("test_") or ".test." in name or name.endswith(".d.ts"):
        return True
    return name == "schema.ts"  # generated from docs/contracts/openapi.json


def source_files(root: Path) -> dict[str, str]:
    """Relative path to text, for every non-exempt backend .py and frontend .ts/.tsx file."""
    out: dict[str, str] = {}
    for base, suffixes in [(b, (".py",)) for b in BACKEND_ROOTS] + [
        (FRONTEND_ROOT, (".ts", ".tsx"))
    ]:
        folder = root / base
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(root).as_posix()
            if path.is_file() and path.suffix in suffixes and not is_exempt(rel):
                out[rel] = path.read_text(encoding="utf-8")
    return out


def size_limit(path: str) -> int:
    if path.endswith(".py") or not path.startswith(FRONTEND_ROOT):
        return OTHER_LIMIT
    rel = path.removeprefix(FRONTEND_ROOT + "/")
    if rel.startswith("pages/") or path.endswith("Page.tsx"):
        return PAGE_LIMIT
    return COMPONENT_LIMIT if path.endswith(".tsx") else OTHER_LIMIT


# ---------------------------------------------------------------- measurements


def size_measurements(files: dict[str, str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for path, text in files.items():
        lines, limit = len(text.splitlines()), size_limit(path)
        if lines > limit:
            result[path] = {"lines": lines, "limit": limit, "sha256": sha256_text(text)}
    return result


def python_imports(path: str, text: str) -> list[str]:
    """Absolute module names imported anywhere in the file, lazy imports included."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    package = path.removesuffix(".py").split("/")
    package = package[1:] if package[0] == "backend" else package  # app/<pkg>/<module>
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - node.level]
                found.append(".".join([*base, *([node.module] if node.module else [])]))
            elif node.module:
                found.append(node.module)
    return found


def domain_package(module: str) -> str | None:
    """'app.identity.deps' to 'identity'; top-level app modules (app.worker) to 'worker'."""
    parts = module.split(".")
    if parts[0] != "app" or len(parts) < 2:
        return None
    return parts[1]


def backend_violations(files: dict[str, str]) -> tuple[list[Violation], set[tuple[str, str]]]:
    violations: list[Violation] = []
    edges: set[tuple[str, str]] = set()
    for path, text in files.items():
        if not path.startswith("backend/app/"):
            continue
        rel = path.removeprefix("backend/app/").split("/")
        owner = rel[0].removesuffix(".py")
        name = rel[-1]
        for module in python_imports(path, text):
            target = domain_package(module)
            if (
                target
                and target != owner
                and owner not in COMPOSITION_MODULES
                and target not in COMPOSITION_MODULES
            ):
                edges.add((owner, target))
            if owner == "platform" and target and target not in ("platform", "settings"):
                violations.append(Violation("platform-imports-domain", path, f"imports {module}"))
            if name == "router.py" and (
                module.split(".")[0] == "sqlalchemy" or module == "app.platform.models"
            ):
                violations.append(Violation("router-persistence", path, f"imports {module}"))
            if name in PURE_FILES and any(
                module == f or module.startswith(f + ".") for f in FORBIDDEN_IN_PURE
            ):
                violations.append(Violation("pure-module-imports", path, f"imports {module}"))
    return violations, edges


def cycle_edges(edges: set[tuple[str, str]]) -> set[tuple[str, str]]:
    """Edges whose two ends sit in the same strongly connected component (they are on a cycle)."""
    graph: dict[str, set[str]] = {}
    for a, b in edges:
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set())
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    component: dict[str, int] = {}

    def visit(node: str) -> None:
        index[node] = low[node] = len(index)
        stack.append(node)
        on_stack.add(node)
        for nxt in graph[node]:
            if nxt not in index:
                visit(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], index[nxt])
        if low[node] == index[node]:
            while True:
                member = stack.pop()
                on_stack.discard(member)
                component[member] = index[node]
                if member == node:
                    break

    for node in sorted(graph):
        if node not in index:
            visit(node)
    return {(a, b) for a, b in edges if component[a] == component[b]}


def relative_target(path: str, spec: str) -> str | None:
    """Resolve a relative import in a frontend file to a path under src/, or None."""
    if not spec.startswith("."):
        return None
    parts = path.removeprefix(FRONTEND_ROOT + "/").split("/")[:-1]
    for piece in spec.split("/"):
        if piece == "..":
            if not parts:
                return None
            parts.pop()
        elif piece not in (".", ""):
            parts.append(piece)
    return "/".join(parts)


def frontend_violations(files: dict[str, str]) -> tuple[list[Violation], dict[str, dict[str, int]]]:
    violations: list[Violation] = []
    counts: dict[str, dict[str, int]] = {"ui-inline-style": {}, "ui-role-check": {}}
    for path, text in files.items():
        if not path.startswith(FRONTEND_ROOT + "/"):
            continue
        rel = path.removeprefix(FRONTEND_ROOT + "/")
        layer = rel.split("/")[0]
        feature = rel.split("/")[1] if layer == "features" and rel.count("/") >= 2 else None
        for spec in IMPORT_RE.findall(text):
            target = relative_target(path, spec)
            if target is None:
                continue
            tlayer = target.split("/")[0]
            tfeature = (
                target.split("/")[1] if tlayer == "features" and target.count("/") >= 1 else None
            )
            if layer in UI_LOWER_LAYERS and tlayer in UI_UPPER_LAYERS:
                violations.append(
                    Violation("ui-layer-direction", path, f"imports {tlayer}/ ({spec})")
                )
            if layer == "theme" and tlayer != "theme":
                violations.append(
                    Violation("ui-layer-direction", path, f"theme imports {tlayer}/ ({spec})")
                )
            if feature and tfeature and feature != tfeature:
                violations.append(
                    Violation("ui-cross-feature", path, f"imports feature {tfeature} ({spec})")
                )
        if path != f"{FRONTEND_ROOT}/api/client.ts" and FETCH_RE.search(text):
            violations.append(
                Violation("ui-direct-fetch", path, "calls fetch() outside api/client.ts")
            )
        style = len(INLINE_STYLE_RE.findall(text))
        if style:
            counts["ui-inline-style"][path] = style
        if layer != "api":
            role = len(ROLE_CHECK_RE.findall(text))
            if role:
                counts["ui-role-check"][path] = role
    return violations, counts


# ---------------------------------------------------------------- baseline and exceptions


def measure(root: Path) -> dict[str, Any]:
    files = source_files(root)
    back, edges = backend_violations(files)
    front, counts = frontend_violations(files)
    hashes = {path: sha256_text(text) for path, text in files.items()}
    return {
        "size": size_measurements(files),
        "violations": sorted({(*v.key(), hashes[v.path]) for v in [*back, *front]}),
        "cycleEdges": sorted(cycle_edges(edges)),
        "counts": {
            rule: {path: {"count": n, "sha256": hashes[path]} for path, n in per_file.items()}
            for rule, per_file in counts.items()
        },
    }


def load_json(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.is_file():
        return default
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def valid_exceptions(data: dict[str, Any]) -> tuple[list[dict[str, str]], list[str]]:
    good: list[dict[str, str]] = []
    problems: list[str] = []
    for entry in data.get("exceptions", []):
        missing = [
            k for k in ("rule", "path", "reason", "approvedBy") if not str(entry.get(k, "")).strip()
        ]
        if missing:
            problems.append(f"exception for {entry.get('path', '?')} lacks {', '.join(missing)}")
        else:
            good.append({k: str(v) for k, v in entry.items()})
    return good, problems


def compare(
    current: dict[str, Any], baseline: dict[str, Any], exceptions: list[dict[str, str]]
) -> dict[str, Any]:
    excepted = {(e["rule"], e["path"]) for e in exceptions}
    new: list[Violation] = []
    baselined = 0
    stale: list[str] = []

    base_size: dict[str, Any] = baseline.get("size", {})
    for path, now in sorted(current["size"].items()):
        if ("size", path) in excepted:
            continue
        before = base_size.get(path)
        if before and before["sha256"] == now["sha256"]:
            baselined += 1
        else:
            why = "modified since the baseline" if before else "new over-limit file"
            new.append(
                Violation("size", path, f"{now['lines']} lines, limit {now['limit']} ({why})")
            )
    stale += [
        f"size: {p} is now within its limit or gone" for p in base_size if p not in current["size"]
    ]

    known = {(v[0], v[1], v[2]): v[3] for v in baseline.get("violations", [])}
    now_keys = {(v[0], v[1], v[2]) for v in current["violations"]}
    for rule, path, detail, digest in current["violations"]:
        if (rule, path) in excepted:
            continue
        if known.get((rule, path, detail)) == digest:
            baselined += 1
        else:
            why = "file modified since the baseline" if (rule, path, detail) in known else "new"
            new.append(Violation(rule, path, f"{detail} ({why})"))
    stale += [f"{k[0]}: {k[1]} {k[2]} is gone" for k in sorted(known) if k not in now_keys]

    known_cycle = {tuple(e) for e in baseline.get("cycleEdges", [])}
    for edge in current["cycleEdges"]:
        if tuple(edge) in known_cycle:
            baselined += 1
        elif ("package-cycle", f"{edge[0]}->{edge[1]}") not in excepted:
            new.append(
                Violation(
                    "package-cycle", f"{edge[0]}->{edge[1]}", "new import edge on a package cycle"
                )
            )

    base_counts: dict[str, dict[str, Any]] = baseline.get("counts", {})
    for rule, per_file in current["counts"].items():
        for path, now in sorted(per_file.items()):
            if (rule, path) in excepted:
                continue
            before = base_counts.get(rule, {}).get(path)
            if before and before["sha256"] == now["sha256"]:
                baselined += 1
            else:
                why = "file modified since the baseline" if before else "new"
                new.append(
                    Violation(rule, path, f"{now['count']} occurrence(s), must be 0 ({why})")
                )
        stale += [
            f"{rule}: {p} is clean or gone" for p in base_counts.get(rule, {}) if p not in per_file
        ]
    return {"new": new, "baselined": baselined, "stale": stale}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--exceptions", type=Path)
    parser.add_argument("--write-baseline", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root: Path = args.root
    baseline_path = args.baseline or root / "scripts" / "structure-baseline.json"
    exceptions_path = args.exceptions or root / "scripts" / "structure-exceptions.json"
    current = measure(root)
    if args.write_baseline:
        data = {"version": 1, **current}
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(
            json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(
            f"structure-check: baseline written to {baseline_path} ({len(current['size'])} oversize files, "
            f"{len(current['violations'])} boundary violations, {len(current['cycleEdges'])} cycle edges)"
        )
        return 0
    if not baseline_path.is_file():
        print(
            f"structure-check: no baseline at {baseline_path}; run with --write-baseline once",
            file=sys.stderr,
        )
        return 2
    exceptions, problems = valid_exceptions(load_json(exceptions_path, {"exceptions": []}))
    if problems:
        print("structure-check: invalid exceptions: " + "; ".join(problems), file=sys.stderr)
        return 2
    report = compare(current, load_json(baseline_path, {}), exceptions)
    new: list[Violation] = report["new"]
    if args.json:
        print(
            json.dumps(
                {
                    "new": [v.text() for v in new],
                    "baselined": report["baselined"],
                    "stale": report["stale"],
                    "exceptions": len(exceptions),
                },
                indent=2,
            )
        )
    else:
        for v in new:
            print(f"NEW  {v.text()}")
        for line in report["stale"]:
            print(f"note stale baseline entry, remove it with --write-baseline: {line}")
        print(
            f"structure-check: {len(new)} new violation(s), {report['baselined']} baselined, "
            f"{len(exceptions)} approved exception(s)"
        )
    return 1 if new else 0


if __name__ == "__main__":
    raise SystemExit(main())
