"""Read a linked file over HTTPS, and only from the public internet.

The link comes from a person, so it must not become a way into the network this server stands in.
Every address a name stands for has to be public, the connection goes to the very address that was
checked (a name that changes its answer in between gains nothing), and each redirect is checked
again. No cookie, no credential and no proxy setting of the server is sent along.
"""

from __future__ import annotations

import ipaddress
import socket
import time
from collections.abc import Callable
from urllib.parse import urljoin

import httpx

from app.documents.pdf_check import MAX_BYTES
from app.sources.links import SourceError, csv_address, host_of

REDIRECTS = 5
SECONDS = 20.0
NOT_SHARED = (
    "The link asks for a sign-in. In Google Sheets choose Share, then "
    "“Anyone with the link” as Viewer."
)
SLOW = "The link took too long to answer. Try again later."
Resolver = Callable[[str], list[str]]

transport: httpx.BaseTransport | None = None  # tests set a MockTransport; never a network call


def lookup(host: str) -> list[str]:
    return [str(info[4][0]) for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]


resolve: Resolver = lookup


def public_address(host: str) -> str:
    try:
        found = [ipaddress.ip_address(a.split("%")[0]) for a in resolve(host)]
    except (OSError, ValueError):
        found = []
    if not found:
        raise SourceError("That web address was not found. Check the link.")
    if any(not a.is_global or a.is_multicast for a in found):
        raise SourceError("That link does not lead to a public web address.")
    return str(found[0])


def _get(client: httpx.Client, link: str, deadline: float) -> tuple[bytes, str | None]:
    """The body, or where the answer sends us."""
    url = httpx.URL(link)
    request = client.build_request(
        "GET",
        url.copy_with(host=public_address(url.host)),
        headers={"Host": url.host, "Accept": "text/csv, text/plain", "Accept-Encoding": "identity"},
        extensions={"sni_hostname": url.host},
    )
    response = client.send(request, stream=True)
    try:
        if response.is_redirect:
            return b"", urljoin(link, response.headers["location"])
        if response.status_code in (401, 403):
            raise SourceError(NOT_SHARED)
        if response.status_code != 200:
            raise SourceError(f"The link answered with an error ({response.status_code}).")
        if "html" in response.headers.get("content-type", ""):
            raise SourceError("The link opens a web page, not a sheet or a CSV file.")
        body = bytearray()
        for chunk in response.iter_bytes():
            body += chunk
            if len(body) > MAX_BYTES:
                raise SourceError("The file is larger than 10 MB.")
            if time.monotonic() > deadline:
                raise SourceError(SLOW)
        return bytes(body), None
    finally:
        response.close()


def read(link: str) -> bytes:
    address: str | None = csv_address(link)
    deadline = time.monotonic() + SECONDS
    try:
        with httpx.Client(timeout=10.0, transport=transport, trust_env=False) as client:
            for _ in range(REDIRECTS + 1):
                assert address is not None
                if time.monotonic() > deadline:
                    raise SourceError(SLOW)
                body, address = _get(client, address, deadline)
                if address is None:
                    return body
                if host_of(address) == "accounts.google.com":
                    raise SourceError(NOT_SHARED)
                if not address.startswith("https://"):
                    raise SourceError("The link leads to an address that is not secure.")
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise SourceError("The link could not be opened. Try again later.") from exc
    raise SourceError("The link leads from one address to the next without end.")
