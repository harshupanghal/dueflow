"""Reading a signed e-invoice code, and telling a genuine one from any other."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.einvoice.signed_code import TrustedKey, read_signed_code
from app.einvoice.trusted_keys import trusted_keys
from tests.u1.einvoice.codes import part, token, trusted
from tests.u1.gst.numbers import BUYER, SELLER


@pytest.mark.parametrize("held_as_text", [True, False])
def test_a_genuine_code_is_read(held_as_text) -> None:
    code = read_signed_code(token(held_as_text=held_as_text), trusted())
    assert code is not None
    assert (code.signature, code.kind, code.invoice_number) == ("valid", "invoice", "INV-9")
    assert (code.invoice_date, code.total) == (date(2026, 12, 5), Decimal("11800.50"))
    assert (code.seller_gst_number, code.buyer_gst_number) == (
        SELLER, BUYER,
    )  # fmt: skip
    assert (code.irn, code.line_count) == ("a" * 64, 2)


def test_a_key_without_an_id_still_proves_a_code() -> None:
    code = read_signed_code(token(), trusted(None))
    assert code is not None and code.signature == "valid"


def test_a_changed_code_is_broken_and_a_foreign_one_unknown() -> None:
    head, _, sign = token().split(".")
    _, other, _ = token(TotInvVal=1).split(".")
    changed = read_signed_code(f"{head}.{other}.{sign}", trusted())
    assert changed is not None and changed.signature == "broken"
    stranger = TrustedKey("K2", rsa.generate_private_key(65537, 2048).public_key())
    foreign = read_signed_code(token(), [stranger])
    assert foreign is not None and foreign.signature == "unknown-key"


@pytest.mark.parametrize("alg", ["none", "HS256"])
def test_the_method_named_in_the_code_is_not_followed(alg) -> None:
    payload = token().split(".")[1]
    forged = f"{part({'alg': alg, 'kid': 'k1'})}.{payload}.{part(b'')}"
    code = read_signed_code(forged, trusted())
    assert code is not None and code.signature == "broken"


def test_what_a_code_leaves_out_stays_unknown() -> None:
    code = read_signed_code(
        token({"Irn": "x", "ItemCnt": "many", "DocDt": "2026-12-05"}), trusted()
    )
    assert code is not None
    assert (code.kind, code.invoice_date, code.total, code.line_count) == (None,) * 4
    assert (code.invoice_number, code.seller_gst_number, code.buyer_gst_number) == ("", None, None)


@pytest.mark.parametrize(
    "text",
    [
        "", "upi://pay?pa=x@bank", "a.b", "*.*.*", "x" * 5000, token([1]), token({"DocNo": "1"}),
        f"{part([1])}.{part({})}.{part(b'x')}", f"{part({})}.{part({'data': 'no'})}.{part(b'x')}",
        f"{part({})}.{part({'data': 5})}.{part(b'x')}",
    ],
)  # fmt: skip
def test_other_codes_are_not_taken_for_one(text) -> None:
    assert read_signed_code(text, trusted()) is None


def test_the_kept_keys_are_the_portals_own() -> None:
    keys = trusted_keys()
    assert len(keys) == 9
    assert all(k.key.key_size == 2048 for k in keys)
    assert [len(k.key_id) for k in keys if k.key_id] == [40] * 8  # as a code names its key
    sandbox = "EDC57DE1358B300BA9F79340A6696831F3C85047"  # pragma: allowlist secret
    assert sandbox not in {k.key_id for k in keys}
