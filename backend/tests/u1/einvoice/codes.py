"""Signed codes made with a key of our own, and a PDF that shows one."""

from __future__ import annotations

import base64
import json
from functools import cache
from typing import Any

import zxingcpp
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.hashes import SHA256
from fpdf import FPDF
from PIL import Image

from app.einvoice.signed_code import TrustedKey
from tests.u1.gst.numbers import BUYER, SELLER

DATA = {
    "SellerGstin": SELLER, "BuyerGstin": BUYER, "DocNo": "INV-9",
    "DocTyp": "INV", "DocDt": "05/12/2026", "TotInvVal": 11800.5, "ItemCnt": 2,
    "MainHsnCode": "7306", "Irn": "a" * 64, "IrnDt": "2026-12-05 10:00:00",
}  # fmt: skip


@cache
def private_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(65537, 2048)


def trusted(key_id: str | None = "K1") -> tuple[TrustedKey, ...]:
    return (TrustedKey(key_id, private_key().public_key()),)


def part(value: object) -> str:
    raw = value if isinstance(value, bytes) else json.dumps(value).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def token(data: Any = None, *, kid: str = "k1", held_as_text: bool = True, **over: Any) -> str:
    held: Any = {**DATA, **over} if data is None else data
    payload = {"iss": "NIC", "data": json.dumps(held) if held_as_text else held}
    signed = f"{part({'alg': 'RS256', 'kid': kid})}.{part(payload)}"
    given = private_key().sign(signed.encode(), padding.PKCS1v15(), SHA256())
    return f"{signed}.{part(given)}"


def pdf_with(*texts: str) -> bytes:
    """One page for each text, with its QR code; an empty text leaves the page without one."""
    pdf = FPDF()
    pdf.set_font("helvetica", size=12)
    for text in texts:
        pdf.add_page()
        pdf.cell(text="Tax invoice")
        if text:
            drawn = memoryview(
                zxingcpp.create_barcode(text, zxingcpp.BarcodeFormat.QRCode).to_image(scale=4)
            )
            size = (drawn.shape[1], drawn.shape[0])
            pdf.image(Image.frombytes("L", size, drawn.tobytes()), x=120, y=20, w=60)
    return bytes(pdf.output())
