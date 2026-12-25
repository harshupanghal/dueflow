"""What a pasted link means: which address answers with the rows of the sheet."""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

LONGEST = 2000


class SourceError(Exception):
    """The sheet cannot be read; the message is for the person and never repeats the link."""


def _google(path: str, query: str, fragment: str) -> str:
    """A sheet's address in the browser turned into the address of its CSV."""
    given = {**parse_qs(fragment), **parse_qs(query)}
    tab = {"gid": given["gid"][0]} if given.get("gid", [""])[0].isdigit() else {}
    published = re.match(r"^/spreadsheets(?:/u/\d+)?/d/e/([\w-]+)/", path)
    if published:
        more = urlencode({"output": "csv", "single": "true", **tab} if tab else {"output": "csv"})
        return f"https://docs.google.com/spreadsheets/d/e/{published[1]}/pub?{more}"
    shared = re.match(r"^/spreadsheets(?:/u/\d+)?/d/([\w-]+)", path)
    if shared:
        more = urlencode({"format": "csv", **tab})
        return f"https://docs.google.com/spreadsheets/d/{shared[1]}/export?{more}"
    raise SourceError("That is not a link to a Google Sheet. Copy it with Share, then Copy link.")


def csv_address(link: str) -> str:
    link = link.strip()
    try:
        parts = urlsplit(link)
        port = parts.port
    except ValueError:
        raise SourceError("That is not a web link. Copy it again.") from None
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() != "https" or not host or len(link) > LONGEST:
        raise SourceError("Paste a link that starts with https://")
    if parts.username or parts.password or port not in (None, 443):
        raise SourceError("Use a link without a user name, password or port in it.")
    if host == "docs.google.com":
        return _google(parts.path, parts.query, parts.fragment)
    query = parts.query
    if host in ("www.dropbox.com", "dropbox.com"):
        query = urlencode({**{k: v[0] for k, v in parse_qs(query).items()}, "dl": "1"})
    return urlunsplit(("https", host, parts.path, query, ""))


def host_of(link: str) -> str:
    return (urlsplit(link).hostname or "").lower()
