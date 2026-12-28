"""Read a mailbox over IMAP, encrypted, and without changing anything in it.

The server's name comes from a person, so it has to stand for a public address, the connection goes
to the very address that was checked, and only to the port for encrypted IMAP. The folder is opened
for reading only and messages are fetched with ``BODY.PEEK``, so none is even marked as read.
"""

from __future__ import annotations

import imaplib
import re
import socket
import ssl
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any

from app.connections.calls import ProviderError
from app.documents.pdf_check import MAX_BYTES
from app.platform.logging import log_error
from app.sources.fetch import public_address
from app.sources.links import SourceError

NAME = "The mailbox"
PORT = 993
SECONDS = 15.0  # for one answer
AT_MOST = 45.0  # for the whole visit
UNREADABLE = "The mailbox sent an answer that could not be read."
_HEADERS = "(UID RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])"
_UID = re.compile(rb"\bUID (\d{1,10})\b")
_SIZE = re.compile(rb"\bRFC822\.SIZE (\d{1,12})\b")
_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


@dataclass(frozen=True)
class Found:
    uid: int
    size: int
    sender: str  # the address the message claims, in small letters
    subject: str
    sent: str


def open_socket(host: str, timeout: float) -> socket.socket:
    try:
        address = public_address(host)
    except SourceError as exc:
        raise ProviderError("That mail server was not found on the internet.") from exc
    plain = socket.create_connection((address, PORT), timeout)
    try:
        return ssl.create_default_context().wrap_socket(plain, server_hostname=host)
    except BaseException:
        plain.close()
        raise


class _Imap(imaplib.IMAP4):
    def _create_socket(self, timeout: float | None) -> socket.socket:
        return open_socket(self.host, timeout or SECONDS)

    def read(self, size: int) -> bytes:
        """The server says how much it will send; it cannot make this one hold more than a file."""
        if size > MAX_BYTES + 1:
            raise self.abort("more than was asked for")
        return super().read(size)


def _cut(client: _Imap) -> None:
    try:
        client.sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass  # it ended by itself just now


@contextmanager
def _visit(host: str, address: str, secret: str) -> Iterator[_Imap]:
    try:
        client = _Imap(host, PORT, timeout=SECONDS)
        watch = threading.Timer(AT_MOST, _cut, [client])  # a server that drips cannot hold us
        watch.daemon = True
        watch.start()
        try:
            try:
                client.login(address, secret)
            except client.abort:
                raise
            except client.error as exc:
                raise ProviderError("The mailbox did not accept the address and password.", 401) from exc  # fmt: skip
            _asked(client.select("INBOX", readonly=True))
            yield client
        finally:
            watch.cancel()
            try:
                client.logout()
            except (imaplib.IMAP4.error, OSError):
                pass  # what was wanted is read by now
    except (imaplib.IMAP4.error, OSError) as exc:
        log_error("provider_unreachable", provider="mailbox", exception_type=type(exc).__name__)
        raise ProviderError("The mailbox could not be reached. Try again later.") from exc


def _asked(answer: tuple[str, Sequence[Any]]) -> Sequence[Any]:
    if answer[0] != "OK":
        raise ProviderError(UNREADABLE)
    return answer[1]


def _since(day: date) -> str:
    return f"{day.day:02d}-{_MONTHS[day.month - 1]}-{day.year}"  # English on every server


def _header(message: EmailMessage, name: str) -> str:
    try:
        return " ".join(str(message[name] or "").split())[:300]
    except (ValueError, LookupError, TypeError, AttributeError):
        return ""  # a header no mail program would write


def _read_headers(raw: bytes) -> tuple[str, str, str]:
    message = message_from_bytes(raw, _class=EmailMessage, policy=policy.default)
    sender = parseaddr(_header(message, "From"))[1].casefold()
    return sender, _header(message, "Subject"), _header(message, "Date")


def _messages(answer: Sequence[Any]) -> Iterator[tuple[bytes, bytes]]:
    """Each fetched text with what the server says around it; the number may stand on either side."""
    for at, item in enumerate(answer):
        if isinstance(item, tuple) and len(item) == 2:
            after = answer[at + 1] if at + 1 < len(answer) else b""
            yield item[0] + b" " + (after if isinstance(after, bytes) else b""), item[1]


def _fetch(client: _Imap, uids: Sequence[int]) -> list[Found]:
    if not uids:
        return []
    found = []
    wanted = ",".join(str(u) for u in uids)
    for around, raw in _messages(_asked(client.uid("FETCH", wanted, _HEADERS))):
        uid, size = _UID.search(around), _SIZE.search(around)
        if uid is None or size is None:
            raise ProviderError(UNREADABLE)
        found.append(Found(int(uid[1]), int(size[1]), *_read_headers(raw)))
    return found


def _usable(address: str) -> bool:
    return address.isascii() and address.isprintable() and not set(address) & set(' "\\')


def check(host: str, address: str, secret: str) -> None:
    with _visit(host, address, secret):
        pass


def newest_from(
    host: str, address: str, secret: str, senders: Sequence[str], since: date, most: int
) -> list[Found]:
    """The newest messages in the inbox from exactly these addresses, newest first."""
    uids: set[int] = set()
    known = {s.casefold() for s in senders if _usable(s)}
    with _visit(host, address, secret) as client:
        for sender in sorted(known):
            asked = client.uid("SEARCH", "FROM", f'"{sender}"', "SINCE", _since(since))
            for part in _asked(asked):
                uids |= {int(n) for n in (part or b"").split() if n.isdigit()}
        found = _fetch(client, sorted(uids, reverse=True)[:most])
    # A server finds parts of an address too; only the whole one counts.
    return sorted((f for f in found if f.sender in known), key=lambda f: -f.uid)


def message_from(host: str, address: str, secret: str, senders: Sequence[str], uid: int) -> bytes | None:  # fmt: skip
    """One whole message, or ``None`` when it is gone or from somebody else."""
    known = {s.casefold() for s in senders}
    with _visit(host, address, secret) as client:
        found = [f for f in _fetch(client, [uid]) if f.uid == uid and f.sender in known]
        if not found:
            return None
        if found[0].size > MAX_BYTES:
            raise ProviderError("This message is larger than 10 MB. Save its files and add them.")
        whole = list(_messages(_asked(client.uid("FETCH", str(uid), "(BODY.PEEK[])"))))
    return whole[0][1] if whole else None
