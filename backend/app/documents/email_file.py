"""Read one saved email (.eml) with fixed code: who, when, what was written, and its files.

Nothing in the email is trusted: the sender's name and date are what the file claims, links are not
followed, HTML is reduced to its text, and an email inside the email is not opened.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser

MAX_PARTS = 100
_OUTLOOK = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
# Where the messages answered to begin, as the usual mail programs write it.
_EARLIER = re.compile(
    r"^(?:-{2,} ?Original Message ?-{2,}|_{10,}|On .{4,200} wrote:|From: .{1,200}|>.*)\s*$",
    re.MULTILINE,
)
_FORWARDED = re.compile(r"^-{2,} ?Forwarded message ?-{2,}\s*$", re.MULTILINE)
_BLOCKS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "blockquote"}
_BROKEN = (ValueError, LookupError, TypeError, AttributeError, RecursionError)


class EmailFileError(ValueError):
    """The message says in words what is wrong with the file."""


@dataclass(frozen=True)
class Attachment:
    name: str
    data: bytes


@dataclass(frozen=True)
class EmailFile:
    sender_name: str
    sender_address: str
    subject: str
    sent_at: str | None  # ISO, with the zone the email gives; None when missing or unreadable
    text: str  # what was written, without the messages it answers
    earlier: str  # those messages, when the mail program quoted them
    attachments: list[Attachment]


class _PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._hidden += tag in ("script", "style", "head")
        if tag in _BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        self._hidden -= tag in ("script", "style", "head") and self._hidden > 0

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def _plain(html: str) -> str:
    reader = _PlainText()
    reader.feed(html)
    reader.close()
    return "".join(reader.parts)


def _tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\x00", "")
    lines = [line.rstrip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _split(text: str) -> tuple[str, str]:
    """What is new, and what it answers. With nothing written above it, the rest is the message."""
    found = _EARLIER.search(text)
    if found is None or not _FORWARDED.sub("", text[: found.start()]).strip():
        return text, ""
    return text[: found.start()].rstrip(), text[found.start() :]


def _leaves(message: EmailMessage) -> Iterator[EmailMessage]:
    """Every part that is not a container; an attached email is one part and stays closed."""
    if message.is_multipart() and message.get_content_maintype() == "multipart":
        for part in message.iter_parts():
            if isinstance(part, EmailMessage):
                yield from _leaves(part)
    else:
        yield message


def _bytes(part: EmailMessage) -> bytes:
    if part.get_content_type() == "message/rfc822":
        return b""  # listed by name, never opened
    data = part.get_payload(decode=True)
    return data if isinstance(data, bytes) else b""


def _is_file(part: EmailMessage) -> bool:
    if part.get_content_disposition() == "attachment":
        return True
    drawn_in_text = part.get_content_disposition() == "inline" or part["Content-ID"]
    if part.get_content_maintype() == "image" and drawn_in_text:
        return False  # a logo in a signature
    return bool(part.get_filename()) or part.get_content_maintype() not in ("text", "image")


def _header(message: EmailMessage, name: str) -> str:
    return " ".join(str(message[name] or "").split())[:300]


def _sent_at(message: EmailMessage) -> str | None:
    try:
        return parsedate_to_datetime(str(message["Date"])).isoformat()
    except _BROKEN:
        return None


def _read(message: EmailMessage) -> EmailFile:
    parts = []
    for part in _leaves(message):
        parts.append(part)
        if len(parts) > MAX_PARTS:
            raise EmailFileError("The email has more parts than DueFlow reads.")
    files = [p for p in parts if _is_file(p)]
    written = [p for p in parts if p not in files and p.get_content_maintype() == "text"]
    plain = [str(p.get_content()) for p in written if p.get_content_type() == "text/plain"]
    html = [_plain(str(p.get_content())) for p in written if p.get_content_type() == "text/html"]
    text, earlier = _split(_tidy("\n".join(plain)) or _tidy("\n".join(html)))
    name, address = parseaddr(_header(message, "From"))
    return EmailFile(
        name,
        address,
        _header(message, "Subject"),
        _sent_at(message),
        text,
        earlier,
        [Attachment(p.get_filename() or "attached email", _bytes(p)) for p in files],
    )


def read_email(data: bytes) -> EmailFile:
    if data.startswith(_OUTLOOK):
        raise EmailFileError(
            "This is an Outlook .msg file. Save the email as .eml, or forward it to yourself first."
        )
    try:
        message = message_from_bytes(data, _class=EmailMessage, policy=policy.default)
        if not message["From"]:
            raise EmailFileError("This is not a saved email (.eml): it names no sender.")
        return _read(message)
    except EmailFileError:
        raise
    except _BROKEN as exc:
        raise EmailFileError("The email cannot be read. Save it again as .eml.") from exc
