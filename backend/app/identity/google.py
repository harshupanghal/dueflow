"""Google sign-in, token side (FR1.2): check a Google ID token and return the address it proves.

The browser gets the ID token from Google's own sign-in script and sends it once to
``POST /auth/google`` (U12 functional spec). Because the token comes through the browser, its
RS256 signature is checked against Google's published keys, then its issuer, audience (our client
ID), expiry and email-verified claims. Keys are fetched over HTTPS and kept for an hour; a token
signed by a key we have not seen triggers one refresh.
"""

from __future__ import annotations

import base64
import json
import threading
from datetime import datetime
from typing import Any

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey, RSAPublicNumbers

from app.identity import security as sec

CERTS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = frozenset({"https://accounts.google.com", "accounts.google.com"})
KEYS_SECONDS = 3600
TIMEOUT_SECONDS = 10.0
CLOCK_SKEW_SECONDS = 60


class GoogleTokenError(Exception):
    """The token does not prove a verified Google address for this app (always answered 401)."""


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _int(text: str) -> int:
    return int.from_bytes(_unb64(text), "big")


class GoogleVerifier:
    def __init__(self, client_id: str, transport: httpx.BaseTransport | None = None) -> None:
        self.client_id = client_id
        self._transport = transport  # tests pass an httpx.MockTransport; never a network call
        self._keys: dict[str, RSAPublicKey] = {}
        self._fetched_at = 0.0
        self._lock = threading.Lock()

    def _refresh(self, now: float) -> None:
        try:
            with httpx.Client(timeout=TIMEOUT_SECONDS, transport=self._transport) as client:
                response = client.get(CERTS_URL)
            response.raise_for_status()
            keys = {
                k["kid"]: RSAPublicNumbers(_int(k["e"]), _int(k["n"])).public_key()
                for k in response.json()["keys"]
                if k.get("kty") == "RSA"
            }
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise GoogleTokenError("keys unavailable") from exc
        self._keys, self._fetched_at = keys, now

    def _key(self, kid: str, now: float) -> RSAPublicKey:
        with self._lock:
            if now - self._fetched_at >= KEYS_SECONDS or kid not in self._keys:
                self._refresh(now)
            key = self._keys.get(kid)
        if key is None:
            raise GoogleTokenError("unknown key")
        return key

    def verify(self, id_token: str, now: datetime) -> str:
        """Return the verified, normalised email address the ID token names."""
        moment = now.timestamp()
        try:
            header_b64, claims_b64, signature_b64 = id_token.split(".")
            header: dict[str, Any] = json.loads(_unb64(header_b64))
            claims: dict[str, Any] = json.loads(_unb64(claims_b64))
            signature = _unb64(signature_b64)
        except (ValueError, json.JSONDecodeError) as exc:
            raise GoogleTokenError("malformed") from exc
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise GoogleTokenError("algorithm")
        key = self._key(header["kid"], moment)
        try:
            key.verify(
                signature,
                f"{header_b64}.{claims_b64}".encode(),
                padding.PKCS1v15(),
                hashes.SHA256(),
            )
        except InvalidSignature as exc:
            raise GoogleTokenError("signature") from exc
        audience = claims.get("aud")
        audiences = audience if isinstance(audience, list) else [audience]
        expires = claims.get("exp")
        if (
            claims.get("iss") not in ISSUERS
            or self.client_id not in audiences
            or not isinstance(expires, int)
            or expires + CLOCK_SKEW_SECONDS <= moment
        ):
            raise GoogleTokenError("claims")
        email = sec.normalise_email(str(claims.get("email", "")))
        if claims.get("email_verified") is not True or not sec.is_valid_email(email):
            raise GoogleTokenError("unverified email")
        return email
