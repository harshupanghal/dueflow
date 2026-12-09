"""Syntax-tree boundary tests (NFR2.2, NFR2.5, NFR7.1, NFR7.2): what the modules may import and call."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from .packchecks import PACKS_ROOT, TOOLS_DIR

BACKEND = Path(__file__).resolve().parents[2]
CHECKS = BACKEND / "fixture_checks"
PURE = (
    "money",
    "dates",
    "groundtruth",
    "packset",
    "review",
    "identifiers",
    "pdfpolicy",
    "imagepolicy",
    "uploads",
    "register",
    "repoguard",
)
READERS = ("readers", "pdfreader")
PURE_BANNED_IMPORTS = {
    "os",
    "sys",
    "pathlib",
    "io",
    "shutil",
    "tempfile",
    "time",
    "random",
    "secrets",
    "pypdf",
    "PIL",
}
BANNED_IMPORTS = {
    "subprocess",
    "multiprocessing",
    "ctypes",
    "importlib",
    "socket",
    "ssl",
    "urllib",
    "http",
    "ftplib",
    "smtplib",
    "requests",
    "httpx",
    "aiohttp",
}
BANNED_CALLS = {"eval", "exec", "compile", "__import__"}
BANNED_ATTRIBUTE_CALLS = {("os", "system"), ("os", "popen")}
CLOCK_ATTRIBUTES = {"now", "today", "utcnow"}


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def imported_roots(module: ast.Module) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(module):
        if isinstance(node, ast.Import):
            roots |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def called_names(module: ast.Module) -> set[str]:
    return {
        n.func.id
        for n in ast.walk(module)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }


def attribute_calls(module: ast.Module) -> set[tuple[str, str]]:
    return {
        (n.func.value.id, n.func.attr)
        for n in ast.walk(module)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name)
    }


def generator_files() -> list[Path]:
    return sorted(TOOLS_DIR.glob("*.py"))


def check_files() -> list[Path]:
    return sorted(CHECKS.glob("*.py"))


def test_the_module_lists_cover_every_file_of_the_package():
    names = {p.stem for p in check_files()} - {"__init__"}
    assert names == set(PURE) | set(READERS)
    assert {p.stem for p in generator_files()} == {
        "money",
        "packdefs",
        "layout",
        "render_pdf",
        "render_image",
        "emit",
        "generate",
    }


@pytest.mark.parametrize("name", PURE)
def test_pure_modules_import_no_file_clock_random_or_library_module_and_call_no_open(name):
    module = tree(CHECKS / f"{name}.py")
    assert imported_roots(module) & PURE_BANNED_IMPORTS == set()
    assert not imported_roots(module) & {"fixture_checks.readers", "fixture_checks.pdfreader"}
    assert "open" not in called_names(module)
    assert not {a for _, a in attribute_calls(module)} & CLOCK_ATTRIBUTES
    for node in ast.walk(module):  # no imports of the reader modules, by any spelling
        if isinstance(node, ast.ImportFrom) and node.module == "fixture_checks":
            assert not {a.name for a in node.names} & set(READERS)


def test_pure_modules_only_import_the_standard_library_and_each_other():
    allowed = {
        "__future__",
        "re",
        "hashlib",
        "decimal",
        "datetime",
        "dataclasses",
        "typing",
        "collections",
        "fixture_checks",
    }
    for name in PURE:
        assert imported_roots(tree(CHECKS / f"{name}.py")) <= allowed, name


@pytest.mark.parametrize("path", [*check_files(), *generator_files()], ids=lambda p: p.name)
def test_generator_and_checks_call_no_dynamic_code_or_process_and_import_no_network_module(path):
    module = tree(path)
    assert imported_roots(module) & BANNED_IMPORTS == set()
    assert called_names(module) & BANNED_CALLS == set()
    assert attribute_calls(module) & BANNED_ATTRIBUTE_CALLS == set()


@pytest.mark.parametrize(
    "path", [CHECKS / "money.py", TOOLS_DIR / "money.py"], ids=["checks", "generator"]
)
def test_money_code_has_no_float_and_no_division(path):
    module = tree(path)
    assert "float" not in called_names(module)
    for node in ast.walk(module):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float)), (
            "float literal"
        )
        assert not (isinstance(node, ast.Name) and node.id == "float"), "float name"
        assert not (
            isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod))
        ), "division"
    assert "Decimal" in imported_names(module)


def imported_names(module: ast.Module) -> set[str]:
    return {a.name for n in ast.walk(module) if isinstance(n, ast.ImportFrom) for a in n.names}


@pytest.mark.parametrize("name", READERS)
def test_reader_modules_return_data_and_raise_no_policy_errors(name):
    module = tree(CHECKS / f"{name}.py")
    policy = set(PURE)
    for node in ast.walk(module):
        assert not isinstance(node, ast.Assert), "a reader must not assert"
        if isinstance(node, ast.ImportFrom) and node.module == "fixture_checks":
            assert not {a.name for a in node.names} & policy
        if isinstance(node, ast.Raise) and node.exc is not None:
            target = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            assert isinstance(target, ast.Name) and target.id == "ReadError", ast.dump(node)
        if isinstance(node, ast.FunctionDef):
            returns = node.returns
            assert not (isinstance(returns, ast.Name) and returns.id == "bool"), (
                f"{node.name} returns a verdict"
            )
            assert not node.name.startswith(("check", "is_", "verify")), (
                f"{node.name} sounds like a decision"
            )
    assert not imported_roots(module) & {f"fixture_checks.{p}" for p in policy}


def test_the_application_imports_none_of_the_generator_packages():
    banned = {"fpdf", "fpdf2", "uharfbuzz", "PIL"}
    offenders = []
    for path in sorted((BACKEND / "app").rglob("*.py")):
        if imported_roots(tree(path)) & banned:
            offenders.append(path.relative_to(BACKEND).as_posix())
    assert offenders == []
    assert PACKS_ROOT.is_dir()
