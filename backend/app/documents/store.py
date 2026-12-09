"""DocumentStore: originals encrypted at rest (NFR2.8, NFR2.10, NFR2.15, C2 file storage).

The local implementation writes ``<root>/<workspace_id>/<document_id>.bin`` holding the AES-256-GCM
ciphertext followed by its 16-byte tag. The random 96-bit nonce and the key id live in the document
row (so keys can rotate and old files stay readable). The workspace id and document id are the
authenticated data, so a file copied under another document's name fails to decrypt. Files are
written under a temporary name and renamed, so a crash never leaves a half-written file under a real
name.
"""

from __future__ import annotations

import contextlib
import os
import secrets
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

TEMP_SUFFIX = ".tmp"


class StoreError(Exception):
    """The file could not be written, found or decrypted. Never carries file contents."""


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    key_id: str
    nonce: bytes


class DocumentStore(Protocol):
    def put(self, workspace_id: str, document_id: str, data: bytes) -> StoredFile: ...

    def get(self, workspace_id: str, document_id: str, stored: StoredFile) -> bytes: ...

    def delete(self, storage_key: str) -> None: ...

    def entries(self) -> Iterator[tuple[str, datetime]]: ...


def _aad(workspace_id: str, document_id: str) -> bytes:
    return f"{workspace_id}|{document_id}".encode()


class LocalEncryptedStore:
    def __init__(self, root: Path, current_key_id: str, key_lookup: Callable[[str], bytes]) -> None:
        self.root = root
        self.current_key_id = current_key_id
        self._key_lookup = key_lookup

    def _path(self, storage_key: str) -> Path:
        path = (self.root / storage_key).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise StoreError("invalid storage key")
        return path

    def put(self, workspace_id: str, document_id: str, data: bytes) -> StoredFile:
        nonce = secrets.token_bytes(12)
        key = self._key_lookup(self.current_key_id)
        ciphertext = AESGCM(key).encrypt(nonce, data, _aad(workspace_id, document_id))
        storage_key = f"{workspace_id}/{document_id}.bin"
        final = self._path(storage_key)
        temporary = final.with_name(final.name + TEMP_SUFFIX)
        try:
            final.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_bytes(ciphertext)
            os.replace(temporary, final)
        except OSError as exc:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise StoreError("could not write the file") from exc
        return StoredFile(storage_key, self.current_key_id, nonce)

    def get(self, workspace_id: str, document_id: str, stored: StoredFile) -> bytes:
        try:
            ciphertext = self._path(stored.storage_key).read_bytes()
        except OSError as exc:
            raise StoreError("the file is missing") from exc
        try:
            key = self._key_lookup(stored.key_id)
            return AESGCM(key).decrypt(stored.nonce, ciphertext, _aad(workspace_id, document_id))
        except InvalidTag as exc:
            raise StoreError("the file failed its integrity check") from exc

    def delete(self, storage_key: str) -> None:
        self._path(storage_key).unlink(missing_ok=True)

    def entries(self) -> Iterator[tuple[str, datetime]]:
        """Every stored file as (storage key, last write time), for the orphan sweep."""
        if not self.root.exists():
            return
        for path in self.root.glob("*/*.bin"):
            yield (
                f"{path.parent.name}/{path.name}",
                datetime.fromtimestamp(path.stat().st_mtime, tz=UTC),
            )
