"""DocumentStore: originals encrypted at rest (NFR2.8, NFR2.10, NFR2.15, C2 file storage).

A stored file, ``<workspace_id>/<document_id>.bin``, is the AES-256-GCM ciphertext followed by its
16-byte tag, wherever it is kept: in a folder (here) or in Amazon S3 (``s3_store.py``). The random
96-bit nonce and the key id live in the document row (so keys can rotate and old files stay
readable). The workspace id and document id are the authenticated data, so a file copied under
another document's name fails to decrypt.
"""

from __future__ import annotations

import contextlib
import os
import secrets
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.platform.logging import log_error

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


class EncryptedStore(ABC):
    """Encrypts and decrypts; a subclass only keeps and returns bytes it cannot read."""

    def __init__(self, current_key_id: str, key_lookup: Callable[[str], bytes]) -> None:
        self.current_key_id = current_key_id
        self._key_lookup = key_lookup

    @abstractmethod
    def _write(self, storage_key: str, data: bytes) -> None: ...

    @abstractmethod
    def _read(self, storage_key: str) -> bytes: ...

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Deleting a file that is not there is not an error."""

    @abstractmethod
    def entries(self) -> Iterator[tuple[str, datetime]]:
        """Every stored file as (storage key, last write time), for the orphan sweep."""

    def put(self, workspace_id: str, document_id: str, data: bytes) -> StoredFile:
        nonce = secrets.token_bytes(12)
        key = self._key_lookup(self.current_key_id)
        storage_key = f"{workspace_id}/{document_id}.bin"
        self._write(storage_key, AESGCM(key).encrypt(nonce, data, _aad(workspace_id, document_id)))
        return StoredFile(storage_key, self.current_key_id, nonce)

    def get(self, workspace_id: str, document_id: str, stored: StoredFile) -> bytes:
        ciphertext = self._read(stored.storage_key)
        try:
            key = self._key_lookup(stored.key_id)
            return AESGCM(key).decrypt(stored.nonce, ciphertext, _aad(workspace_id, document_id))
        except InvalidTag as exc:
            raise StoreError("the file failed its integrity check") from exc


class LocalEncryptedStore(EncryptedStore):
    """A folder on this computer. Files are written under a temporary name and renamed, so a crash
    never leaves a half-written file under a real name."""

    def __init__(self, root: Path, current_key_id: str, key_lookup: Callable[[str], bytes]) -> None:
        super().__init__(current_key_id, key_lookup)
        self.root = root

    def _path(self, storage_key: str) -> Path:
        path = (self.root / storage_key).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise StoreError("invalid storage key")
        return path

    def _write(self, storage_key: str, data: bytes) -> None:
        final = self._path(storage_key)
        temporary = final.with_name(final.name + TEMP_SUFFIX)
        try:
            final.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_bytes(data)
            os.replace(temporary, final)
        except OSError as exc:
            with contextlib.suppress(OSError):
                temporary.unlink(missing_ok=True)
            raise StoreError("could not write the file") from exc

    def _read(self, storage_key: str) -> bytes:
        try:
            return self._path(storage_key).read_bytes()
        except OSError as exc:
            raise StoreError("the file is missing") from exc

    def delete(self, storage_key: str) -> None:
        try:
            self._path(storage_key).unlink(missing_ok=True)
        except OSError as exc:
            raise StoreError("could not delete the file") from exc

    def entries(self) -> Iterator[tuple[str, datetime]]:
        if not self.root.exists():
            return
        for path in self.root.glob("*/*.bin"):
            yield (
                f"{path.parent.name}/{path.name}",
                datetime.fromtimestamp(path.stat().st_mtime, tz=UTC),
            )


def discard(store: DocumentStore, storage_key: str) -> None:
    """Delete a file nothing points to any more. What the person did is saved already, so a failure
    here is not theirs to see: the orphan sweep deletes the file later."""
    try:
        store.delete(storage_key)
    except StoreError:
        log_error("file_delete_failed", error_kind="store_error")
