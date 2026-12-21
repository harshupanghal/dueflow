"""Wiring of outside-world services onto ``app.state`` (mail, AI extractor, file store).

Defaults are the local implementations: the file mailbox and the encrypted local file store. The AI
extractor is added by the extraction module. Tests pass doubles through ``create_app``.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.delivery.mail import FileMailbox, MailProvider
from app.delivery.smtp_mail import SmtpMail
from app.documents.store import LocalEncryptedStore
from app.platform.logging import log_event
from app.settings import Settings


def build_services(app: FastAPI, settings: Settings, injected: dict[str, object]) -> None:
    """Attach ``mail``, ``store`` (and ``extractor``) to ``app.state``; injected doubles win."""
    mail: MailProvider = FileMailbox(settings.mailbox_root)
    if settings.smtp_host:
        mail = SmtpMail(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password.get_secret_value(),
            from_address=settings.smtp_from or None,
            allowlist=settings.email_allowlist,
        )
    log_event("mail_provider_selected", provider="smtp" if settings.smtp_host else "file")
    app.state.mail = mail
    app.state.store = LocalEncryptedStore(
        settings.document_root, settings.file_key_current, settings.file_key_bytes
    )
    for name, value in injected.items():
        setattr(app.state, name, value)
