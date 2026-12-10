"""Builds the worker's handler table from settings (used by ``python -m app.worker``)."""

from __future__ import annotations

from app.documents.store import LocalEncryptedStore
from app.extraction import reply_job
from app.extraction.gemini import GeminiExtractor
from app.extraction.provider import AiExtractor, AnthropicExtractor
from app.extraction.service import make_handler
from app.platform.db import Database
from app.platform.job_types import Handler
from app.settings import Settings


def build_extractor(settings: Settings) -> AiExtractor | None:
    if settings.ai_api_key is None:
        return None
    key = settings.ai_api_key.get_secret_value()
    if settings.ai_provider == "gemini":
        return GeminiExtractor(key, settings.ai_model)
    return AnthropicExtractor(key, settings.ai_model)


def build_handlers(
    settings: Settings, db: Database, extractor: AiExtractor | None = None
) -> dict[str, Handler]:
    store = LocalEncryptedStore(
        settings.document_root, settings.file_key_current, settings.file_key_bytes
    )
    extractor = extractor or build_extractor(settings)
    return {
        "extraction": make_handler(db, store, extractor),
        reply_job.KIND: reply_job.make_handler(db, extractor),
    }
