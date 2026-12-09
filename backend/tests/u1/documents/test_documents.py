"""Step 13: encrypted store, upload checks, 207 results, download and orphan sweep."""

from __future__ import annotations

import io
import os
from datetime import timedelta
from pathlib import Path

import pytest
from pypdf import PdfWriter
from sqlalchemy import select, text

from app.audit.recorder import entries_for_test
from app.documents import pdf_check
from app.documents.service import clean_name, sweep_orphans
from app.documents.store import LocalEncryptedStore, StoredFile, StoreError
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.models import Case, Document
from app.settings import Settings
from tests.u1.apihelp import INVOICE_LINES, PO_LINES, build_pdf, new_case, signed_in

pytestmark = pytest.mark.db

PO = build_pdf(PO_LINES)
INVOICE = build_pdf(INVOICE_LINES)


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, ws_id, db, settings, tmp_path


def upload(client, case_id, *files, document_type="po"):
    return client.post(
        f"/v1/cases/{case_id}/documents",
        files=[("files", (name, data, "application/pdf")) for name, data in files],
        data={"documentType": document_type},
    )


def test_accepts_a_pdf_and_moves_the_case_to_documents_ready(env) -> None:
    client, ws_id, db, _, _ = env
    case = new_case(client)
    r = upload(client, case["caseId"], ("po.pdf", PO))
    assert r.status_code == 207 and r.json()["refused"] == []
    (accepted,) = r.json()["accepted"]
    detail = client.get(f"/v1/cases/{case['caseId']}").json()
    assert detail["state"] == "documents-ready" and detail["contentVersion"] == 1
    assert detail["documents"][0]["documentId"] == accepted["documentId"]
    assert (
        detail["documents"][0]["pageCount"] == 1
        and len(detail["documents"][0]["contentHash"]) == 64
    )
    assert [
        d["name"] for d in client.get(f"/v1/cases/{case['caseId']}/documents").json()["items"]
    ] == ["po.pdf"]
    with db.begin() as s:
        assert "document-uploaded" in [e.action for e in entries_for_test(s, ws_id)]


def test_stored_bytes_are_encrypted_and_download_round_trips(env) -> None:
    client, ws_id, db, settings, _ = env
    case = new_case(client)
    doc_id = upload(client, case["caseId"], ("po.pdf", PO)).json()["accepted"][0]["documentId"]
    with db.begin() as s:
        key = s.get(Document, doc_id).storage_key
    on_disk = (settings.document_root / key).read_bytes()
    assert PO[:20] not in on_disk and b"PURCHASE ORDER" not in on_disk and b"%PDF" not in on_disk
    r = client.get(f"/v1/documents/{doc_id}")
    assert r.status_code == 200 and r.content == PO
    assert (
        r.headers["content-type"] == "application/pdf" and r.headers["cache-control"] == "no-store"
    )
    assert "attachment" in r.headers["content-disposition"]
    with db.begin() as s:
        assert "document-viewed" in [e.action for e in entries_for_test(s, ws_id)]


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", "empty"),
        (b"hello this is text", "unsupported"),
        (b"\x89PNG\r\n\x1a\n" + b"0" * 100, "unsupported"),
        (b"%PDF-1.4\nthis is not a real pdf body", "corrupted"),
        (b"%PDF-" + b"0" * (pdf_check.MAX_BYTES + 10), "too_large"),
    ],
)
def test_each_refusal_reason(env, data, reason) -> None:
    client = env[0]
    case = new_case(client)
    r = upload(client, case["caseId"], ("bad.pdf", data))
    assert (
        r.status_code == 207
        and r.json()["accepted"] == []
        and r.json()["refused"] == [{"name": "bad.pdf", "reason": reason}]
    )
    detail = client.get(f"/v1/cases/{case['caseId']}").json()
    assert detail["state"] == "new" and detail["contentVersion"] == 0 and detail["documents"] == []


def test_password_protected_pdf_is_refused(env) -> None:
    client = env[0]
    case = new_case(client)
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.encrypt("secret")
    buffer = io.BytesIO()
    writer.write(buffer)
    r = upload(client, case["caseId"], ("locked.pdf", buffer.getvalue()))
    assert r.json()["refused"] == [{"name": "locked.pdf", "reason": "password_protected"}]


def test_name_does_not_decide_the_type(env) -> None:
    client = env[0]
    case = new_case(client)
    assert (
        upload(client, case["caseId"], ("fake.pdf", b"just text")).json()["refused"][0]["reason"]
        == "unsupported"
    )
    assert (
        upload(client, case["caseId"], ("report.txt", PO)).json()["accepted"][0]["name"]
        == "report.txt"
    )


def test_partial_acceptance_keeps_the_good_file(env) -> None:
    client = env[0]
    case = new_case(client)
    r = upload(client, case["caseId"], ("po.pdf", PO), ("bad.pdf", b""), ("po-again.pdf", PO))
    body = r.json()
    assert [a["name"] for a in body["accepted"]] == ["po.pdf"]
    assert {(f["name"], f["reason"]) for f in body["refused"]} == {
        ("bad.pdf", "empty"),
        ("po-again.pdf", "duplicate"),
    }


def test_duplicate_content_and_duplicate_type_are_refused(env) -> None:
    client = env[0]
    case = new_case(client)
    assert upload(client, case["caseId"], ("po.pdf", PO)).json()["accepted"]
    assert (
        upload(client, case["caseId"], ("copy.pdf", PO), document_type="invoice").json()["refused"][
            0
        ]["reason"]
        == "duplicate"
    )
    assert (
        upload(client, case["caseId"], ("po2.pdf", INVOICE), document_type="po").json()["refused"][
            0
        ]["reason"]
        == "duplicate"
    )
    assert upload(client, case["caseId"], ("inv.pdf", INVOICE), document_type="invoice").json()[
        "accepted"
    ]


def test_more_than_ten_files_in_one_request(env) -> None:
    client = env[0]
    case = new_case(client)
    files = [(f"f{i}.pdf", build_pdf([f"file {i}"])) for i in range(12)]
    body = upload(client, case["caseId"], *files).json()
    reasons = [r["reason"] for r in body["refused"]]
    assert (
        len(body["accepted"]) == 1
        and reasons.count("too_many_files") == 1
        and reasons.count("duplicate") == 10
    )


def test_case_with_ten_documents_refuses_the_next(env, monkeypatch) -> None:
    client = env[0]
    monkeypatch.setattr(pdf_check, "MAX_FILES_PER_CASE", 2)
    case = new_case(client)
    assert upload(client, case["caseId"], ("a.pdf", PO), document_type="po").json()["accepted"]
    assert upload(client, case["caseId"], ("b.pdf", INVOICE), document_type="invoice").json()[
        "accepted"
    ]
    r = upload(client, case["caseId"], ("c.pdf", build_pdf(["c"])), document_type="other").json()
    assert r["refused"] == [{"name": "c.pdf", "reason": "too_many_files"}]


def test_bad_document_type_is_422_and_other_workspace_is_404(
    env, settings, migrated_db, tmp_path
) -> None:
    client, _, db, _, _ = env
    case = new_case(client)
    assert upload(client, case["caseId"], ("po.pdf", PO), document_type="memo").status_code == 422
    other, _, _ = signed_in(settings, db, tmp_path, "intruder@globex.example.test", "Intruder")
    assert upload(other, case["caseId"], ("po.pdf", PO)).status_code == 404
    doc_id = upload(client, case["caseId"], ("po.pdf", PO)).json()["accepted"][0]["documentId"]
    assert other.get(f"/v1/documents/{doc_id}").status_code == 404
    assert other.get(f"/v1/cases/{case['caseId']}/documents").status_code == 404


def test_upload_in_awaiting_approval_is_refused_and_changes_nothing(env) -> None:
    client, _, db, _, _ = env
    case = new_case(client)
    upload(client, case["caseId"], ("po.pdf", PO))
    with db.begin() as s:
        c = s.get(Case, case["caseId"])
        c.state = "awaiting-approval"
    r = upload(client, case["caseId"], ("inv.pdf", INVOICE), document_type="invoice")
    assert r.status_code == 409 and r.json()["error"]["code"] == "transition_refused"
    with db.begin() as s:
        assert len(s.execute(select(Document)).scalars().all()) == 1


def test_missing_file_on_disk_gives_a_clean_error(env) -> None:
    client, _, db, settings, _ = env
    case = new_case(client)
    doc_id = upload(client, case["caseId"], ("po.pdf", PO)).json()["accepted"][0]["documentId"]
    with db.begin() as s:
        key = s.get(Document, doc_id).storage_key
    (settings.document_root / key).unlink()
    r = client.get(f"/v1/documents/{doc_id}")
    assert r.status_code == 500 and r.json()["error"]["code"] == "server_error"


def test_store_failure_is_reported_and_nothing_is_kept(env, monkeypatch) -> None:
    client = env[0]
    store = client.app.state.store

    def broken(ws, doc, data):
        raise StoreError("disk full")

    monkeypatch.setattr(store, "put", broken)
    case = new_case(client)
    r = upload(client, case["caseId"], ("a.pdf", PO)).json()
    assert r["accepted"] == [] and r["refused"] == [{"name": "a.pdf", "reason": "corrupted"}]
    assert client.get(f"/v1/cases/{case['caseId']}").json()["documents"] == []


def test_concurrent_upload_of_the_same_type_keeps_one_and_removes_the_loser_file(
    env, monkeypatch
) -> None:
    client, _, db, settings, _ = env
    store = client.app.state.store
    case = new_case(client)
    real_put = store.put

    def racing(ws, doc, data):
        stored = real_put(ws, doc, data)
        with db.begin() as s:  # another request stores a different po for the same case first
            s.add(Document(
                document_id="11111111-1111-1111-1111-111111111111", workspace_id=ws, case_id=case["caseId"],
                document_type="po", content_hash="f" * 64, original_name="winner.pdf", mime_type="application/pdf",
                size_bytes=10, page_count=1, storage_key=f"{ws}/winner.bin",
                uploaded_by=s.execute(select(Case.created_by)).scalars().first(),
                uploaded_at=utc_now(), key_id="k1", nonce=b"0" * 12,
            ))  # fmt: skip
        return stored

    monkeypatch.setattr(store, "put", racing)
    r = upload(client, case["caseId"], ("mine.pdf", PO)).json()
    assert r["accepted"] == [] and r["refused"] == [{"name": "mine.pdf", "reason": "duplicate"}]
    assert list(settings.document_root.glob("*/*.bin")) == []


def test_clean_name_strips_paths_and_controls() -> None:
    assert clean_name("../../etc/passwd") == "passwd"
    assert clean_name("C:\\dir\\file.pdf") == "file.pdf"
    assert clean_name("  \n ") == "document.pdf"
    assert clean_name("a\x00b.pdf") == "a_b.pdf"
    assert len(clean_name("x" * 400)) == 255


# --- the store on its own -------------------------------------------------------------------


@pytest.fixture()
def store(tmp_path: Path, settings: Settings) -> LocalEncryptedStore:
    return LocalEncryptedStore(tmp_path / "docs", "k1", settings.file_key_bytes)


def test_store_round_trip_and_tampering(store: LocalEncryptedStore, tmp_path: Path) -> None:
    stored = store.put("ws1", "doc1", b"hello document")
    assert store.get("ws1", "doc1", stored) == b"hello document"
    path = store.root / stored.storage_key
    assert b"hello" not in path.read_bytes()
    data = bytearray(path.read_bytes())
    data[0] ^= 0xFF
    path.write_bytes(bytes(data))
    with pytest.raises(StoreError, match="integrity"):
        store.get("ws1", "doc1", stored)


def test_store_binds_workspace_and_document_ids(store: LocalEncryptedStore) -> None:
    stored = store.put("ws1", "doc1", b"secret")
    with pytest.raises(StoreError):
        store.get("ws2", "doc1", stored)
    with pytest.raises(StoreError):
        store.get("ws1", "doc2", stored)


def test_key_rotation_reads_old_files_with_their_key_id(tmp_path: Path, settings: Settings) -> None:
    old = LocalEncryptedStore(tmp_path / "docs", "k1", settings.file_key_bytes)
    stored_old = old.put("ws", "d1", b"old data")
    new = LocalEncryptedStore(tmp_path / "docs", "k2", settings.file_key_bytes)
    stored_new = new.put("ws", "d2", b"new data")
    assert (stored_old.key_id, stored_new.key_id) == ("k1", "k2")
    assert (
        new.get("ws", "d1", stored_old) == b"old data"
        and new.get("ws", "d2", stored_new) == b"new data"
    )
    with pytest.raises(StoreError):  # reading with the wrong key id fails the integrity check
        new.get("ws", "d1", StoredFile(stored_old.storage_key, "k2", stored_old.nonce))


def test_store_rejects_path_escape_and_missing_and_write_failure(
    store: LocalEncryptedStore, tmp_path: Path
) -> None:
    with pytest.raises(StoreError):
        store.get("w", "d", StoredFile("../../outside.bin", "k1", b"0" * 12))
    with pytest.raises(StoreError, match="missing"):
        store.get("w", "d", StoredFile("w/d.bin", "k1", b"0" * 12))
    blocker = tmp_path / "blocked"
    blocker.write_text("a file, not a directory")
    broken = LocalEncryptedStore(blocker, "k1", store._key_lookup)
    with pytest.raises(StoreError, match="write"):
        broken.put("w", "d", b"x")


def test_entries_of_an_empty_store_and_delete_is_idempotent(store: LocalEncryptedStore) -> None:
    assert list(store.entries()) == []
    stored = store.put("w", "d", b"x")
    store.delete(stored.storage_key)
    store.delete(stored.storage_key)
    assert list(store.entries()) == []


def test_orphan_sweep_removes_only_old_unreferenced_files(env) -> None:
    client, _, db, settings, _ = env
    case = new_case(client)
    kept = upload(client, case["caseId"], ("po.pdf", PO)).json()["accepted"][0]["documentId"]
    store = client.app.state.store
    orphan = store.put("some-ws", "orphan-doc", b"crash leftover")
    fresh = store.put("some-ws", "fresh-doc", b"still uploading")
    old = settings.document_root / orphan.storage_key
    past = (utc_now() - timedelta(hours=2)).timestamp()
    os.utime(old, (past, past))
    assert sweep_orphans(db, store, now=utc_now) == 1
    assert not old.exists() and (settings.document_root / fresh.storage_key).exists()
    with db.begin() as s:
        assert (settings.document_root / s.get(Document, kept).storage_key).exists()
    assert sweep_orphans(db, store, now=utc_now) == 0
    assert (
        sweep_orphans(db, store, now=lambda: utc_now() + timedelta(days=1)) == 1
    )  # the fresh one ages out
