"""The document store the settings name: Amazon S3 when there is a bucket, else a folder.

``python -m app.documents.open_store`` writes, reads and deletes one small file, so a release finds
out whether the store works before anyone uploads to it (infra/server/deploy.sh).
"""

from __future__ import annotations

from app.documents.store import DocumentStore, LocalEncryptedStore, StoreError
from app.platform.context import new_id
from app.settings import Settings


def open_store(settings: Settings) -> DocumentStore:
    keys = (settings.file_key_current, settings.file_key_bytes)
    if settings.document_bucket:
        from app.documents.s3_store import S3EncryptedStore  # large; only loaded where it is used

        return S3EncryptedStore(settings.document_bucket, *keys)
    return LocalEncryptedStore(settings.document_root, *keys)


def try_store(store: DocumentStore) -> None:
    """Raises ``StoreError`` when a file cannot be written, read back and deleted."""
    name, text = new_id(), b"a file to try the store with"
    stored = store.put("store-check", name, text)
    if store.get("store-check", name, stored) != text:
        raise StoreError("the file came back different")
    store.delete(stored.storage_key)


if __name__ == "__main__":
    from app.settings import load_settings

    try_store(open_store(load_settings()))
