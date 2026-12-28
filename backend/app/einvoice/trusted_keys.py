"""The public keys the government's e-invoice portals sign with, as they publish them.

``keys.json`` names where each came from. The portals change keys about once a year: a code signed
with a newer key is reported as signed by a key DueFlow does not have, never as genuine.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from app.einvoice.signed_code import TrustedKey

FILE = Path(__file__).with_name("keys.json")


@cache
def trusted_keys() -> tuple[TrustedKey, ...]:
    found = []
    for entry in json.loads(FILE.read_text())["keys"]:
        name = entry["kid"]  # a fingerprint, written in pairs; the oldest key has none
        key = load_pem_public_key(entry["publicKey"].encode())
        if not isinstance(key, RSAPublicKey):
            raise ValueError("an e-invoice key that is not an RSA key")
        found.append(TrustedKey(name and name.replace(":", ""), key))
    return tuple(found)
