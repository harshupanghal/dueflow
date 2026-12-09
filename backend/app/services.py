"""Wiring of outside-world services onto ``app.state`` (mail, AI extractor, file store).

Defaults are the local implementations: the file mailbox and the encrypted local file store. The AI
extractor is added by the extraction module. Tests pass doubles through ``create_app``.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.delivery.mail import FileMailbox
from app.documents.store import LocalEncryptedStore
from app.settings import Settings


def build_services(app: FastAPI, settings: Settings, injected: dict[str, object]) -> None:
    """Attach ``mail``, ``store`` (and ``extractor``) to ``app.state``; injected doubles win."""
    app.state.mail = FileMailbox(settings.mailbox_root)
    app.state.store = LocalEncryptedStore(
        settings.document_root, settings.file_key_current, settings.file_key_bytes
    )
    for name, value in injected.items():
        setattr(app.state, name, value)
