"""Documents in S3: the same encrypted files, through boto3 to a stand-in on this computer."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.documents.open_store import open_store, try_store
from app.documents.s3_store import S3EncryptedStore
from app.documents.store import LocalEncryptedStore, StoredFile, StoreError, discard
from app.lifecycle.maintenance import DailySweep
from app.platform.context import utc_now
from app.platform.models import Document
from app.settings import Settings, load_settings
from tests.u1.apihelp import PO_LINES, build_pdf, new_case, signed_in
from tests.u1.conftest import make_test_env
from tests.u1.documents.fake_s3 import FakeS3, fake_s3

BUCKET = "dueflow-files-test"


@pytest.fixture()
def s3(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    for name in ("AWS_PROFILE", "AWS_SESSION_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    with fake_s3(BUCKET) as (fake, address):
        for name, value in {
            "AWS_ENDPOINT_URL_S3": address,
            "AWS_DEFAULT_REGION": "ap-south-1",
            "AWS_ACCESS_KEY_ID": "made-up",
            "AWS_SECRET_ACCESS_KEY": "made-up",  # pragma: allowlist secret
            "AWS_CONFIG_FILE": str(tmp_path / "no-config"),
            "AWS_SHARED_CREDENTIALS_FILE": str(tmp_path / "no-credentials"),
            "AWS_EC2_METADATA_DISABLED": "true",
        }.items():
            monkeypatch.setenv(name, value)
        yield fake


@pytest.fixture()
def s3_settings(tmp_path: Path) -> Settings:
    return load_settings({**make_test_env(tmp_path), "DOCUMENT_BUCKET": BUCKET})


def test_the_bucket_setting_chooses_the_store(s3, settings, s3_settings) -> None:
    assert isinstance(open_store(settings), LocalEncryptedStore)
    assert isinstance(open_store(s3_settings), S3EncryptedStore)
    try_store(open_store(settings))
    try_store(open_store(s3_settings))
    assert s3.requests == 3 and s3.files == {}  # written, read, deleted


def test_a_file_comes_back_and_s3_holds_only_what_it_cannot_read(s3, s3_settings) -> None:
    store = open_store(s3_settings)
    stored = store.put("ws1", "doc1", b"hello document")
    assert list(s3.files) == ["ws1/doc1.bin"] and b"hello" not in s3.files["ws1/doc1.bin"]
    assert store.get("ws1", "doc1", stored) == b"hello document"
    with pytest.raises(StoreError, match="integrity"):
        store.get("ws2", "doc1", stored)


def test_files_copied_from_the_folder_can_be_read_as_they_are(s3, settings, s3_settings) -> None:
    folder = open_store(settings)
    stored = folder.put("ws1", "doc1", b"from before the move")
    s3.files[stored.storage_key] = (settings.document_root / stored.storage_key).read_bytes()
    assert open_store(s3_settings).get("ws1", "doc1", stored) == b"from before the move"


def test_the_listing_goes_on_to_the_last_page(s3, s3_settings) -> None:
    store = open_store(s3_settings)
    for number in range(5):
        store.put("ws1", f"doc{number}", b"x")
    assert [key for key, _ in store.entries()] == [f"ws1/doc{n}.bin" for n in range(5)]
    assert all(at.tzinfo is not None for _, at in store.entries())
    store.delete("ws1/doc0.bin")
    store.delete("ws1/doc0.bin")  # not there any more: not an error
    assert len(s3.files) == 4


def test_a_missing_file_and_a_refusal_are_store_errors(s3, s3_settings) -> None:
    store = open_store(s3_settings)
    nowhere = StoredFile("ws1/none.bin", "k1", b"0" * 12)
    with pytest.raises(StoreError, match="read"):
        store.get("ws1", "none", nowhere)
    s3.refuse = "AccessDenied"
    for attempt in (
        lambda: store.put("ws1", "doc1", b"x"),
        lambda: store.get("ws1", "none", nowhere),
        lambda: store.delete("ws1/none.bin"),
        lambda: list(store.entries()),
        lambda: try_store(store),
    ):
        with pytest.raises(StoreError):
            attempt()
    discard(store, "ws1/none.bin")  # logged; the daily sweep tries again


def test_access_is_read_again_from_the_file_the_server_renews(
    s3, s3_settings, monkeypatch, tmp_path
) -> None:
    """The way the server hands over its access (infra/server/aws.conf, files-access.sh)."""
    monkeypatch.delenv("AWS_ACCESS_KEY_ID")
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY")
    access, config = tmp_path / "access.json", tmp_path / "aws.conf"
    config.write_text(f"[default]\ncredential_process = cat {access}\n")
    monkeypatch.setenv("AWS_CONFIG_FILE", str(config))

    def renew(hours: float) -> None:
        access.write_text(
            json.dumps(
                {
                    "Version": 1,
                    "AccessKeyId": "made-up",
                    "SecretAccessKey": "made-up",  # pragma: allowlist secret
                    "SessionToken": "made-up",
                    "Expiration": (utc_now() + timedelta(hours=hours)).isoformat(),
                }
            )
        )

    renew(-1)
    store = open_store(s3_settings)
    with pytest.raises(StoreError):  # ran out, and nobody renewed it
        store.put("ws1", "doc1", b"x")
    renew(1)
    store.put("ws1", "doc1", b"x")
    assert "ws1/doc1.bin" in s3.files


@pytest.mark.db
def test_a_case_document_is_uploaded_read_and_swept_in_s3(
    s3: FakeS3, s3_settings, migrated_db, tmp_path
) -> None:
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(s3_settings, migrated_db, tmp_path, "owner@acme.example.test")
    pdf = build_pdf(PO_LINES)
    files = [("files", ("po.pdf", pdf, "application/pdf"))]
    path = f"/v1/cases/{new_case(client)['caseId']}/documents"
    added = client.post(path, files=files, data={"documentType": "po"}).json()["accepted"]
    assert client.get(f"/v1/documents/{added[0]['documentId']}").content == pdf
    assert not s3_settings.document_root.exists()

    store = client.app.state.store
    store.put("some-ws", "left-behind", b"x")
    sweep = DailySweep(db, store)
    sweep.run()  # too new to be called left behind
    assert len(s3.files) == 2
    sweep.run(now=lambda: utc_now() + timedelta(hours=1))  # already done today
    assert len(s3.files) == 2
    sweep.run(now=lambda: utc_now() + timedelta(days=1, hours=1))
    with db.begin() as s:
        assert list(s3.files) == [s.execute(select(Document.storage_key)).scalar_one()]
