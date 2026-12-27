"""Wiring of outside-world services onto ``app.state`` (mail, AI extractor, file store).

Defaults are the local implementations: the file mailbox and the encrypted local file store. The AI
extractor is added by the extraction module. Tests pass doubles through ``create_app``.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.delivery.mail import FileMailbox, MailProvider
from app.delivery.resend_mail import ResendMail
from app.delivery.smtp_mail import SmtpMail
from app.documents.service import original_reader
from app.documents.store import LocalEncryptedStore
from app.identity.google import GoogleVerifier
from app.platform.logging import log_error, log_event
from app.settings import Settings


def _mail_setup(settings: Settings, provider: str) -> dict[str, object]:
    """Where mail goes, for the startup log: host, port and the sending domain, never a secret."""
    sender = settings.smtp_from or settings.smtp_user
    domain = sender.rsplit("@", 1)[1] if "@" in sender else None
    if provider == "smtp":
        return {
            "smtp_host": settings.smtp_host,
            "smtp_port": settings.smtp_port,
            "from_domain": domain,
        }
    if provider == "resend":
        return {"from_domain": domain}
    return {}


def build_services(app: FastAPI, settings: Settings, injected: dict[str, object]) -> None:
    """Attach ``mail``, ``store`` (and ``extractor``) to ``app.state``; injected doubles win."""
    mail: MailProvider = FileMailbox(settings.mailbox_root)
    provider = "file"
    if settings.resend_api_key.get_secret_value():
        provider = "resend"
        mail = ResendMail(
            api_key=settings.resend_api_key.get_secret_value(),
            from_address=settings.smtp_from or settings.smtp_user,
        )
    elif settings.smtp_host:
        provider = "smtp"
        mail = SmtpMail(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password.get_secret_value(),
            from_address=settings.smtp_from or None,
        )
    log_event("mail_provider_selected", provider=provider, **_mail_setup(settings, provider))
    if provider == "file" and settings.environment != "local":
        log_error("mail_not_configured")  # hosted, but mail only reaches MAILBOX_ROOT on disk
    app.state.mail = mail
    app.state.store = LocalEncryptedStore(
        settings.document_root, settings.file_key_current, settings.file_key_bytes
    )
    app.state.google = (
        GoogleVerifier(settings.google_client_id) if settings.google_client_id else None
    )
    for name, value in injected.items():
        setattr(app.state, name, value)
    app.state.read_original = original_reader(app.state.store)
