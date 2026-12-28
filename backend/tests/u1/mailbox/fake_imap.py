"""A small IMAP server on this machine, so that the real client code talks to a real socket."""

from __future__ import annotations

import re
import socket
import threading
from email.message import EmailMessage


def letter(sender: str, subject: str = "Invoice INV-9", body: str = "We received 90.") -> bytes:
    message = EmailMessage()
    message["From"], message["Subject"] = sender, subject
    message["Date"] = "Sat, 05 Dec 2026 10:00:00 +0530"
    message.set_content(body)
    return message.as_bytes()


class FakeImap:
    def __init__(self) -> None:
        self.secret = "app-pass"  # pragma: allowlist secret
        self.letters: dict[int, bytes] = {}
        self.sizes: dict[int, int] = {}  # what it claims, where that is not the truth
        self.heard: list[str] = []
        self.says: dict[str, bytes] = {}  # a command, and the lines to answer it with instead
        self._listening = socket.create_server(("127.0.0.1", 0))
        self.port = self._listening.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def close(self) -> None:
        self._listening.close()

    def open_socket(self, host: str, timeout: float) -> socket.socket:
        self.host = host
        return socket.create_connection(("127.0.0.1", self.port), timeout)

    def _serve(self) -> None:
        while True:
            try:
                line, _ = self._listening.accept()
            except OSError:
                return
            with line, line.makefile("rb") as heard:
                line.sendall(b"* OK ready\r\n")
                try:
                    for raw in heard:
                        tag, command = raw.decode().strip().split(" ", 1)
                        self.heard.append(command)
                        line.sendall(self._answer(tag, command))
                except OSError:
                    pass  # the client left

    def _answer(self, tag: str, command: str) -> bytes:
        ok = f"{tag} OK done\r\n".encode()
        for start, said in self.says.items():
            if command.startswith(start):
                return said.replace(b"TAG", tag.encode())
        if command == "CAPABILITY":
            return b"* CAPABILITY IMAP4rev1\r\n" + ok
        if command.startswith("LOGIN"):
            return ok if f'"{self.secret}"' in command else f"{tag} NO wrong\r\n".encode()
        if command.startswith("EXAMINE"):
            return b"* 1 EXISTS\r\n" + ok
        if command.startswith("UID SEARCH"):
            wanted = re.findall(r'FROM "([^"]*)"', command)[0].encode()
            hits = [str(u) for u, raw in self.letters.items() if wanted in raw.split(b"\n\n")[0]]
            return f"* SEARCH {' '.join(hits)}\r\n".encode() + ok
        if command.startswith("UID FETCH"):
            _, _, uids, what = command.split(" ", 3)
            return b"".join(self._fetched(int(u), what) for u in uids.split(",")) + ok
        return (b"* BYE\r\n" if command == "LOGOUT" else b"") + ok

    def _fetched(self, uid: int, what: str) -> bytes:
        raw = self.letters.get(uid)
        if raw is None:
            return b""
        if "HEADER" in what:
            size = self.sizes.get(uid, len(raw))
            head = raw.split(b"\n\n")[0] + b"\n\n"
            first = f"* 1 FETCH (RFC822.SIZE {size} BODY[HEADER.FIELDS (FROM SUBJECT DATE)] "
            return first.encode() + f"{{{len(head)}}}\r\n".encode() + head + f" UID {uid})\r\n".encode()  # fmt: skip
        return f"* 1 FETCH (UID {uid} BODY[] {{{len(raw)}}}\r\n".encode() + raw + b")\r\n"
