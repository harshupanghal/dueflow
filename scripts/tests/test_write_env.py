"""The settings file a release writes on the server (infra/server/write_env.py)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "infra" / "server" / "write_env.py"
spec = importlib.util.spec_from_file_location("write_env", SCRIPT)
assert spec and spec.loader
write_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(write_env)

SETTINGS = {
    "DOMAIN": "dueflow.example.org",
    "POSTGRES_PASSWORD": "made-up",  # pragma: allowlist secret
    "SESSION_SECRET": "made-up$HOME #x",  # pragma: allowlist secret
    "FILE_KEY_CURRENT": "k1",
    "FILE_KEY_k1": "made-up==",  # pragma: allowlist secret
}


def answer(settings: dict[str, str]) -> str:
    return json.dumps(
        {
            "Parameters": [
                {"Name": f"/dueflow/production/{k}", "Value": v} for k, v in settings.items()
            ]
        }
    )


def test_every_setting_is_written_as_it_is() -> None:
    lines = write_env.env_file(answer(SETTINGS)).splitlines()
    assert sorted(lines) == sorted(f"{k}='{v}'" for k, v in SETTINGS.items())


@pytest.mark.parametrize(
    "name", ["DOMAIN", "POSTGRES_PASSWORD", "SESSION_SECRET", "FILE_KEY_CURRENT"]
)
def test_a_missing_setting_is_named(name: str) -> None:
    with pytest.raises(ValueError, match=name):
        write_env.env_file(answer({k: v for k, v in SETTINGS.items() if k != name}))


def test_the_current_file_key_must_be_there() -> None:
    with pytest.raises(ValueError, match="FILE_KEY_CURRENT"):
        write_env.env_file(answer({**SETTINGS, "FILE_KEY_CURRENT": "k2"}))


@pytest.mark.parametrize("value", ["a'b", "a\nEVIL=1", "a\rb"])
def test_a_value_cannot_add_a_setting(value: str) -> None:
    with pytest.raises(ValueError, match="AI_API_KEY"):
        write_env.env_file(answer({**SETTINGS, "AI_API_KEY": value}))


def test_an_error_never_shows_a_value() -> None:
    bad = answer({**SETTINGS, "AI_API_KEY": "sensitive'value"})
    run = subprocess.run([sys.executable, str(SCRIPT)], input=bad, capture_output=True, text=True)
    assert run.returncode == 1 and run.stdout == ""
    assert "AI_API_KEY" in run.stderr and "sensitive" not in run.stderr


def test_an_unreadable_answer_is_an_error() -> None:
    for text in ("", "{}"):
        run = subprocess.run(
            [sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True
        )
        assert run.returncode == 1 and run.stdout == ""
