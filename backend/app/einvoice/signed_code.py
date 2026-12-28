"""What a signed e-invoice code says, and whether the government signed it. Fixed code, no I/O.

The code is a JSON web token signed with RS256. Whatever its header names, only that method and only
the public keys kept in ``keys.json`` are used.
"""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.hashes import SHA256

from app.rules.money import parse_amount

LONGEST = 4300  # characters; the most a QR code can hold
KINDS = {"INV": "invoice", "CRN": "credit-note", "DBN": "debit-note"}


@dataclass(frozen=True)
class TrustedKey:
    key_id: str | None
    key: RSAPublicKey


@dataclass(frozen=True)
class SignedCode:
    signature: str  # valid | broken | unknown-key
    irn: str
    kind: str | None
    invoice_number: str
    invoice_date: date | None
    total: Decimal | None
    seller_gst_number: str | None
    buyer_gst_number: str | None
    line_count: int | None


def _part(text: str) -> bytes:
    return base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)


def _object(raw: str | bytes) -> dict[str, Any]:
    found = json.loads(raw, parse_float=Decimal)
    if not isinstance(found, dict):
        raise ValueError("not an object")
    return found


def _signature(signed: bytes, given: bytes, key_id: str, keys: Sequence[TrustedKey]) -> str:
    for trusted in keys:
        try:
            trusted.key.verify(given, signed, PKCS1v15(), SHA256())
        except InvalidSignature:
            continue
        return "valid"
    return "broken" if any(k.key_id == key_id for k in keys) else "unknown-key"


def _day(value: object) -> date | None:
    try:
        return datetime.strptime(str(value), "%d/%m/%Y").date()
    except ValueError:
        return None


def _words(data: dict[str, Any], key: str, longest: int) -> str:
    return " ".join(str(data.get(key) or "").split())[:longest]


def read_signed_code(text: str, keys: Sequence[TrustedKey]) -> SignedCode | None:
    """``None`` when the text is some other code, such as one for paying."""
    parts = text.strip().split(".")
    if len(text) > LONGEST or len(parts) != 3:
        return None
    try:
        header, payload = _object(_part(parts[0])), _object(_part(parts[1]))
        given, held = _part(parts[2]), payload.get("data")
        data = _object(held) if isinstance(held, str) else held
    except (ValueError, binascii.Error, RecursionError):
        return None
    if not isinstance(data, dict) or not data.get("Irn"):
        return None
    count = str(data.get("ItemCnt", ""))
    return SignedCode(
        signature=_signature(
            f"{parts[0]}.{parts[1]}".encode(), given, str(header.get("kid", "")).upper(), keys
        ),
        irn=_words(data, "Irn", 64),
        kind=KINDS.get(_words(data, "DocTyp", 3).upper()),
        invoice_number=_words(data, "DocNo", 60),
        invoice_date=_day(data.get("DocDt")),
        total=parse_amount(str(data.get("TotInvVal", ""))),
        seller_gst_number=_words(data, "SellerGstin", 15).upper() or None,
        buyer_gst_number=_words(data, "BuyerGstin", 15).upper() or None,
        line_count=int(count) if count.isascii() and count.isdigit() and len(count) < 6 else None,
    )
