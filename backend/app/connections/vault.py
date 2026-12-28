"""Keys of outside accounts, encrypted as documents are: AES-256-GCM with the FILE_KEY settings.

The workspace and the connection are the authenticated data, so a secret copied to another row does
not open there. What is sealed here is never sent back to a browser, logged or audited.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.settings import Settings


class VaultError(RuntimeError):
    """The stored keys do not open. Never carries what they hold."""


@dataclass(frozen=True)
class Sealed:
    data: bytes
    key_id: str
    nonce: bytes


def _bound_to(workspace_id: str, record_id: str) -> bytes:
    return f"{workspace_id}|{record_id}".encode()


def seal(settings: Settings, workspace_id: str, record_id: str, values: dict[str, str]) -> Sealed:
    nonce = secrets.token_bytes(12)
    key_id = settings.file_key_current
    cipher = AESGCM(settings.file_key_bytes(key_id))
    data = cipher.encrypt(nonce, json.dumps(values).encode(), _bound_to(workspace_id, record_id))
    return Sealed(data, key_id, nonce)


def unseal(settings: Settings, workspace_id: str, record_id: str, sealed: Sealed) -> dict[str, str]:
    cipher = AESGCM(settings.file_key_bytes(sealed.key_id))
    try:
        plain = cipher.decrypt(sealed.nonce, sealed.data, _bound_to(workspace_id, record_id))
    except InvalidTag as exc:
        raise VaultError("the stored keys failed their integrity check") from exc
    values: dict[str, str] = json.loads(plain)
    return values
