"""Reading a saved email: only what is in it, and nothing in it is opened or run."""

from __future__ import annotations

from email.message import EmailMessage

import pytest

from app.documents import email_file
from app.documents.email_file import EmailFileError, read_email


def _message(text: str | None = "The quantity is wrong.", **headers: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = headers.get("sender", "Ana Rao <ana@globex.example.test>")
    message["Subject"] = headers.get("subject", "Invoice INV-1")
    message["Date"] = headers.get("date", "Sun, 01 Mar 2026 10:00:00 +0530")
    if text is not None:
        message.set_content(text)
    return message


def test_who_when_what_and_the_files() -> None:
    message = _message()
    message.add_attachment(b"%PDF-1", maintype="application", subtype="pdf", filename="बिल.pdf")
    read = read_email(message.as_bytes())
    assert (read.sender_name, read.sender_address) == ("Ana Rao", "ana@globex.example.test")
    assert (read.subject, read.sent_at) == ("Invoice INV-1", "2026-03-01T10:00:00+05:30")
    assert (read.text, read.earlier) == ("The quantity is wrong.", "")
    assert [(a.name, a.data) for a in read.attachments] == [("बिल.pdf", b"%PDF-1")]


@pytest.mark.parametrize(
    "marker",
    [
        "On Mon, 2 Mar 2026 at 10:00, Harish <h@acme.example.test> wrote:",
        "-----Original Message-----",
        "________________________________",
        "> We sent 100.",
    ],
)
def test_the_messages_it_answers_are_kept_apart(marker: str) -> None:
    read = read_email(_message(f"We received 80.\n\n{marker}\n> We sent 100.").as_bytes())
    assert read.text == "We received 80."
    assert read.earlier.startswith(marker)


def test_a_forwarded_email_is_all_there_is() -> None:
    text = "---------- Forwarded message ---------\nFrom: Ana <a@b.test>\n\nWe received 80."
    read = read_email(_message(text).as_bytes())
    assert (read.text, read.earlier) == (text, "")


def test_html_is_reduced_to_its_text() -> None:
    message = _message(None)
    message.set_content(
        "<head><title>x</title></head><style>p{}</style><p>We received   80 &amp; not 100.</p>"
        "<script>alert(1)</script><p>Ana</p></script>",
        subtype="html",
    )
    assert read_email(message.as_bytes()).text == "We received 80 & not 100.\nAna"


def test_plain_text_wins_over_html_and_a_signature_logo_is_no_file() -> None:
    message = _message("Plain.")
    message.add_alternative("<p>Html.</p><img src='cid:logo'>", subtype="html")
    html = message.get_payload()[1]
    html.add_related(b"\x89PNG", maintype="image", subtype="png", cid="<logo>")
    read = read_email(message.as_bytes())
    assert (read.text, read.attachments) == ("Plain.", [])


def test_an_email_inside_the_email_is_named_but_never_opened() -> None:
    inner = _message("Secret.")
    inner.add_attachment(b"%PDF-1", maintype="application", subtype="pdf", filename="in.pdf")
    message = _message()
    message.add_attachment(inner)
    [only] = read_email(message.as_bytes()).attachments
    assert (only.name, only.data) == ("attached email", b"")


def test_a_missing_or_impossible_date_is_unknown() -> None:
    raw = b"From: a@b.test\nDate: yesterday\n\nHello"
    assert read_email(raw).sent_at is None
    assert read_email(b"From: a@b.test\n\nHello").sent_at is None


def test_header_lines_cannot_be_smuggled_in() -> None:
    raw = b"From: a@b.test\nSubject: =?utf-8?q?Hi=0D=0AFrom:_x@y.test?=\n\nHello"
    assert read_email(raw).subject == "Hi From: x@y.test"


@pytest.mark.parametrize(
    ("data", "words"),
    [
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "Outlook .msg"),
        (b"%PDF-1.7 not an email", "not a saved email"),
        (b"", "not a saved email"),
        (
            b"From: a@b.test\nContent-Type: text/plain; charset=nonsense\n\nHello \xff",
            "cannot be read",
        ),
    ],
)
def test_other_files_are_refused_in_words(data: bytes, words: str) -> None:
    with pytest.raises(EmailFileError, match=words):
        read_email(data)


def test_too_many_parts_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(email_file, "MAX_PARTS", 1)
    message = _message()
    message.add_attachment(b"x", maintype="application", subtype="pdf", filename="a.pdf")
    with pytest.raises(EmailFileError, match="more parts"):
        read_email(message.as_bytes())
