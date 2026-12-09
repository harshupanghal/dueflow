"""Step 19: the file mailbox and the failing and hanging doubles (C8, BR8.5, NFR10.6)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from app.delivery.doubles import FailingMail, HangingMail
from app.delivery.mail import FileMailbox, MailError, read_mailbox


def test_approved_message_file_has_one_recipient_and_the_key(tmp_path: Path) -> None:
    box = FileMailbox(tmp_path / "box")
    mid = box.send_approved_message(
        to="a@b.example.test", subject="S", body="B", attachments=[], idempotency_key="appr-1"
    )
    (message,) = read_mailbox(box.root)
    assert (
        message["to"] == "a@b.example.test" and message["subject"] == "S" and message["body"] == "B"
    )
    assert message["idempotencyKey"] == "appr-1" and message["providerMessageId"] == mid
    assert not any(
        p.name.endswith(".tmp") for p in box.root.iterdir()
    )  # written atomically, no leftovers
    assert "cc" not in message and "bcc" not in message


def test_system_mail_uses_a_template(tmp_path: Path) -> None:
    box = FileMailbox(tmp_path / "box")
    box.send_system_mail(
        to="a@b.example.test", template="verify", variables={"link": "http://x/verify?token=t"}
    )
    (message,) = read_mailbox(box.root)
    assert message["kind"] == "system" and "http://x/verify?token=t" in message["body"]
    with pytest.raises(KeyError):
        box.send_system_mail(to="a@b.example.test", template="nope", variables={})


def test_unwritable_mailbox_is_a_rejected_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(MailError) as err:
        FileMailbox(blocker / "box").send_approved_message(
            to="a@b.example.test", subject="S", body="B", attachments=[], idempotency_key="k"
        )
    assert err.value.kind == "rejected"


def test_read_mailbox_of_a_missing_folder_and_ordering(tmp_path: Path) -> None:
    assert read_mailbox(tmp_path / "none") == []
    box = FileMailbox(tmp_path / "box")
    for i in range(3):
        box.send_approved_message(
            to="a@b.example.test", subject=f"S{i}", body="B", attachments=[], idempotency_key=str(i)
        )
        time.sleep(0.01)
    assert [m["subject"] for m in read_mailbox(box.root)] == ["S0", "S1", "S2"]
    (box.root / "notes.txt").write_text("ignored")
    assert len(read_mailbox(box.root)) == 3
    json.loads(next(box.root.glob("*.json")).read_text())


def test_doubles_count_calls_and_fail_as_told() -> None:
    failing = FailingMail("unknown")
    with pytest.raises(MailError) as err:
        failing.send_approved_message(
            to="a@b.example.test", subject="S", body="B", attachments=[], idempotency_key="k"
        )
    with pytest.raises(MailError):
        failing.send_system_mail(to="a@b.example.test", template="verify", variables={})
    assert err.value.kind == "unknown" and failing.calls == 2
    hanging = HangingMail(seconds=0.01)
    assert (
        hanging.send_approved_message(
            to="a@b.example.test", subject="S", body="B", attachments=[], idempotency_key="k"
        )
        == "late-message-id"
    )
    assert (
        hanging.send_system_mail(to="a@b.example.test", template="verify", variables={})
        == "late-message-id"
    )
    assert hanging.calls == 2
