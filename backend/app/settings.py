"""Application settings (NFR2.11, NFR3.3, NFR9.x).

One settings object read from environment variables. Secret fields use ``SecretStr`` so logging the
object never prints them. Startup refuses a missing required setting and refuses a non-local
database unless ``DATA_CLASS=synthetic`` (only synthetic documents may be used on a hosted database).
"""

from __future__ import annotations

import base64
import os
from collections.abc import Mapping
from pathlib import Path

from pydantic import BaseModel, ConfigDict, SecretStr
from sqlalchemy.engine import make_url

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", ""}
FILE_KEY_PREFIX = "FILE_KEY_"
BACKEND_ROOT = Path(__file__).resolve().parent.parent


class SettingsError(RuntimeError):
    """Raised at startup when a setting is missing or unsafe."""


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    database_url: SecretStr
    data_class: str
    environment: str
    session_secret: SecretStr
    file_key_current: str
    file_keys: dict[str, SecretStr]
    ai_api_key: SecretStr | None
    document_root: Path
    document_bucket: str = ""  # set: documents are kept in this S3 bucket, not in document_root
    mailbox_root: Path
    app_origin: str
    cors_origins: tuple[str, ...]
    db_pool_size: int
    db_max_overflow: int
    ai_model: str
    ai_provider: str = "anthropic"
    smtp_host: str = ""  # empty: mail is written to MAILBOX_ROOT instead of sent
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = ""  # empty: mail appears to come from smtp_user (Gmail-style); set when the
    # SMTP login isn't an email address (e.g. Resend's fixed "resend" username)
    resend_api_key: SecretStr = SecretStr("")  # set: mail goes over Resend's HTTPS API, not SMTP
    google_client_id: str = ""  # set: POST /auth/google accepts ID tokens issued for this client

    zoho_client_id: str = ""  # set with its secret: an Owner can connect Zoho Books
    zoho_client_secret: SecretStr = SecretStr("")

    @property
    def secure_cookie(self) -> bool:
        return self.environment != "local"

    def file_key_bytes(self, key_id: str) -> bytes:
        try:
            return base64.b64decode(self.file_keys[key_id].get_secret_value(), validate=True)
        except KeyError as exc:
            raise SettingsError(f"no file key named {key_id}") from exc


def _is_local(database_url: str) -> bool:
    url = make_url(database_url)
    return (url.host or "") in LOCAL_HOSTS


def normalise_database_url(raw: str) -> str:
    url = make_url(raw)
    if url.drivername in ("postgresql", "postgres"):
        url = url.set(drivername="postgresql+psycopg")
    return url.render_as_string(hide_password=False)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from ``env`` (default: the process environment) or refuse to start."""
    source = os.environ if env is None else env

    def required(name: str) -> str:
        value = source.get(name, "").strip()
        if not value:
            raise SettingsError(f"required setting {name} is missing")
        return value

    database_url = normalise_database_url(required("DATABASE_URL"))
    data_class = source.get("DATA_CLASS", "").strip()
    if not _is_local(database_url):
        if data_class != "synthetic":
            raise SettingsError(
                "DATABASE_URL points at a hosted database: set DATA_CLASS=synthetic to confirm "
                "that only synthetic documents will be used (NFR3.3)"
            )
        if "sslmode=require" not in database_url and "sslmode=verify" not in database_url:
            raise SettingsError("a hosted DATABASE_URL must use sslmode=require (NFR2.10)")
    file_key_current = required("FILE_KEY_CURRENT")
    file_keys = {
        name[len(FILE_KEY_PREFIX) :]: SecretStr(value)
        for name, value in source.items()
        if name.startswith(FILE_KEY_PREFIX) and name != "FILE_KEY_CURRENT"
    }
    if file_key_current not in file_keys:
        raise SettingsError(
            f"FILE_KEY_CURRENT names {file_key_current} but FILE_KEY_{file_key_current} is not set"
        )
    ai_key = source.get("AI_API_KEY", "").strip()
    ai_provider = source.get("AI_PROVIDER", "").strip().lower() or "anthropic"
    if ai_provider not in ("anthropic", "gemini"):
        raise SettingsError("AI_PROVIDER must be anthropic or gemini")
    if ai_provider == "gemini" and not source.get("AI_MODEL", "").strip():
        raise SettingsError("AI_PROVIDER=gemini needs AI_MODEL")
    cors = tuple(
        o.strip().rstrip("/") for o in source.get("CORS_ORIGINS", "").split(",") if o.strip()
    )
    smtp_host = source.get("SMTP_HOST", "").strip()
    smtp_user = source.get("SMTP_USER", "").strip()
    smtp_password = source.get("SMTP_PASSWORD", "").strip()
    if smtp_host.lower().endswith("gmail.com"):
        # Google shows an App Password in four groups; the spaces are not part of it
        smtp_password = "".join(smtp_password.split())
    smtp_from = source.get("SMTP_FROM", "").strip()
    if smtp_host and not (smtp_user and smtp_password):
        raise SettingsError("SMTP_HOST needs SMTP_USER and SMTP_PASSWORD")
    resend_api_key = source.get("RESEND_API_KEY", "").strip()
    if resend_api_key and not (smtp_from or smtp_user):
        raise SettingsError("RESEND_API_KEY needs SMTP_FROM, the address mail is sent from")
    environment = source.get("ENVIRONMENT", "local").strip() or "local"
    app_origin = source.get("APP_ORIGIN", "").strip().rstrip("/")
    if not app_origin:
        if environment != "local":
            # Without it every sign-in is refused (the Origin check) and emailed links point at
            # localhost, so a hosted deploy must name its own address.
            raise SettingsError(
                "required setting APP_ORIGIN is missing (e.g. https://app.example.com)"
            )
        app_origin = "http://localhost:5173"
    return Settings(
        resend_api_key=SecretStr(resend_api_key),
        google_client_id=source.get("GOOGLE_CLIENT_ID", "").strip(),
        zoho_client_id=source.get("ZOHO_CLIENT_ID", "").strip(),
        zoho_client_secret=SecretStr(source.get("ZOHO_CLIENT_SECRET", "").strip()),
        smtp_host=smtp_host,
        smtp_port=int(source.get("SMTP_PORT", "").strip() or "587"),
        smtp_user=smtp_user,
        smtp_password=SecretStr(smtp_password),
        smtp_from=smtp_from,
        database_url=SecretStr(database_url),
        data_class=data_class,
        environment=environment,
        session_secret=SecretStr(required("SESSION_SECRET")),
        file_key_current=file_key_current,
        file_keys=file_keys,
        ai_api_key=SecretStr(ai_key) if ai_key else None,
        ai_provider=ai_provider,
        document_root=Path(source.get("DOCUMENT_ROOT") or BACKEND_ROOT / ".data" / "documents"),
        document_bucket=source.get("DOCUMENT_BUCKET", "").strip(),
        mailbox_root=Path(source.get("MAILBOX_ROOT") or BACKEND_ROOT / ".mailbox"),
        app_origin=app_origin,
        cors_origins=cors,
        db_pool_size=int(source.get("DB_POOL_SIZE", "5")),
        db_max_overflow=int(source.get("DB_MAX_OVERFLOW", "5")),
        ai_model=source.get("AI_MODEL", "claude-sonnet-4-5").strip(),
    )
