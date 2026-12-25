"""Settings: missing required values and the hosted-database refusal (NFR3.3, NFR2.11)."""

from pathlib import Path

import pytest

from app.settings import SettingsError, load_settings
from tests.u1.conftest import make_test_env


def test_valid_local_settings_load(tmp_path: Path) -> None:
    s = load_settings(make_test_env(tmp_path))
    assert s.app_origin == "http://localhost:5173"
    assert s.secure_cookie is False
    assert len(s.file_key_bytes("k1")) == 32


@pytest.mark.parametrize("missing", ["DATABASE_URL", "SESSION_SECRET", "FILE_KEY_CURRENT"])
def test_missing_required_setting_refuses_start(tmp_path: Path, missing: str) -> None:
    env = make_test_env(tmp_path)
    del env[missing]
    with pytest.raises(SettingsError, match=missing):
        load_settings(env)


def test_current_key_must_exist(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    env["FILE_KEY_CURRENT"] = "nope"
    with pytest.raises(SettingsError, match="FILE_KEY_nope"):
        load_settings(env)


def test_smtp_from_defaults_empty_and_can_be_set(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    assert load_settings(env).smtp_from == ""
    env["SMTP_HOST"] = "smtp.resend.com"
    env["SMTP_USER"] = "resend"
    env["SMTP_PASSWORD"] = "re_x"  # pragma: allowlist secret
    env["SMTP_FROM"] = "noreply@example.test"
    assert load_settings(env).smtp_from == "noreply@example.test"


@pytest.mark.parametrize(
    ("host", "used"),
    [("smtp.gmail.com", "aaaabbbbccccdddd"), ("smtp.example.test", "aaaa bbbb cccc dddd")],
)
def test_a_gmail_app_password_works_with_or_without_its_spaces(
    tmp_path: Path, host: str, used: str
) -> None:
    env = make_test_env(tmp_path)
    env["SMTP_HOST"], env["SMTP_USER"] = host, "me@example.test"
    env["SMTP_PASSWORD"] = "aaaa bbbb cccc dddd"  # pragma: allowlist secret
    assert load_settings(env).smtp_password.get_secret_value() == used


def test_hosted_database_needs_synthetic_acknowledgement(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    env["DATABASE_URL"] = "postgresql://u:p@ep-example.neon.tech/db?sslmode=require"
    with pytest.raises(SettingsError, match="DATA_CLASS=synthetic"):
        load_settings(env)
    env["DATA_CLASS"] = "synthetic"
    s = load_settings(env)
    assert s.database_url.get_secret_value().startswith("postgresql+psycopg://")


def test_hosted_database_needs_tls(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    env.update(DATABASE_URL="postgresql://u:p@ep-example.neon.tech/db", DATA_CLASS="synthetic")
    with pytest.raises(SettingsError, match="sslmode"):
        load_settings(env)


def test_secrets_are_masked_when_settings_are_printed(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    env["AI_API_KEY"] = "sk-test-not-real"
    text = repr(load_settings(env))
    assert "sk-test-not-real" not in text
    assert "test-session-secret" not in text
    assert "dueflow-test-only" not in text


def test_hosted_environment_needs_app_origin(tmp_path: Path) -> None:
    env = {**make_test_env(tmp_path), "ENVIRONMENT": "production"}
    del env["APP_ORIGIN"]
    with pytest.raises(SettingsError, match="APP_ORIGIN"):
        load_settings(env)


def test_local_app_origin_defaults_and_trailing_slash_is_dropped(tmp_path: Path) -> None:
    env = make_test_env(tmp_path)
    del env["APP_ORIGIN"]
    assert load_settings(env).app_origin == "http://localhost:5173"
    env["APP_ORIGIN"] = "https://app.example.test/"
    env["CORS_ORIGINS"] = "https://other.example.test/"
    s = load_settings(env)
    assert s.app_origin == "https://app.example.test"
    assert s.cors_origins == ("https://other.example.test",)


def test_resend_needs_a_from_address(tmp_path: Path) -> None:
    env = {**make_test_env(tmp_path), "RESEND_API_KEY": "re_x"}  # pragma: allowlist secret
    with pytest.raises(SettingsError, match="SMTP_FROM"):
        load_settings(env)
    env["SMTP_FROM"] = "mail@example.test"
    assert load_settings(env).resend_api_key.get_secret_value() == "re_x"


def test_google_client_id_is_optional(tmp_path: Path) -> None:
    assert load_settings(make_test_env(tmp_path)).google_client_id == ""
    env = {**make_test_env(tmp_path), "GOOGLE_CLIENT_ID": " cid.apps.googleusercontent.com "}
    assert load_settings(env).google_client_id == "cid.apps.googleusercontent.com"
