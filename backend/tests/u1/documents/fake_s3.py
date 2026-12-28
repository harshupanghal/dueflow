"""A stand-in for Amazon S3 on this computer: real HTTP, so boto3 itself is part of what is tested."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

PAGE = 2  # few per page, so the listing has to ask for the next one


class FakeS3:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.refuse: str | None = None  # an S3 error code for every request
        self.requests = 0


@contextmanager
def fake_s3(bucket: str) -> Iterator[tuple[FakeS3, str]]:
    fake = FakeS3()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # answers "may I send this?", which boto3 waits for

        def log_message(self, *_: object) -> None:
            pass

        def _answer(self, status: int, body: bytes = b"") -> None:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _error(self, status: int, code: str) -> None:
            self._answer(status, f"<Error><Code>{code}</Code></Error>".encode())

        def _handle(self) -> None:
            fake.requests += 1
            address = urlsplit(self.path)
            asked, _, key = unquote(address.path).lstrip("/").partition("/")
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if fake.refuse:
                self._error(403, fake.refuse)
            elif asked != bucket:
                self._error(404, "NoSuchBucket")
            elif self.command == "PUT":
                fake.files[key] = body
                self._answer(200)
            elif self.command == "DELETE":
                fake.files.pop(key, None)
                self._answer(204)
            elif key:
                if key in fake.files:
                    self._answer(200, fake.files[key])
                else:
                    self._error(404, "NoSuchKey")
            else:
                self._list(parse_qs(address.query))

        def _list(self, query: dict[str, list[str]]) -> None:
            after = query.get("continuation-token", [""])[0]
            left = [k for k in sorted(fake.files) if k > after]
            now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
            items = "".join(
                f"<Contents><Key>{k}</Key><LastModified>{now}</LastModified></Contents>"
                for k in left[:PAGE]
            )
            more = len(left) > PAGE
            last = left[:PAGE][-1] if left else ""
            token = f"<NextContinuationToken>{last}</NextContinuationToken>" * more
            self._answer(
                200,
                f"<ListBucketResult><IsTruncated>{str(more).lower()}</IsTruncated>{token}{items}"
                "</ListBucketResult>".encode(),
            )

        do_GET = do_PUT = do_DELETE = _handle  # noqa: N815 - names the base class looks for

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield fake, f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
