"""Pasted links and reading them: never into a private network, never more than a sheet."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from app.sources import fetch
from app.sources.links import SourceError, csv_address

SHEET = "https://docs.google.com/spreadsheets/d/abc_-1"
CSV = {"content-type": "text/csv"}


@pytest.mark.parametrize(
    ("link", "address"),
    [
        (f"{SHEET}/edit?usp=sharing", f"{SHEET}/export?format=csv"),
        (f" {SHEET}/edit?gid=0#gid=12 ", f"{SHEET}/export?format=csv&gid=0"),
        (f"{SHEET}/edit#gid=12", f"{SHEET}/export?format=csv&gid=12"),
        (SHEET, f"{SHEET}/export?format=csv"),
        (
            "https://docs.google.com/spreadsheets/d/e/2PACX-1/pubhtml?gid=7&single=true",
            "https://docs.google.com/spreadsheets/d/e/2PACX-1/pub?output=csv&single=true&gid=7",
        ),
        (
            "https://docs.google.com/spreadsheets/d/e/2PACX-1/pub?output=csv",
            "https://docs.google.com/spreadsheets/d/e/2PACX-1/pub?output=csv",
        ),
        (
            "https://www.dropbox.com/scl/fi/x/s.csv?rlkey=k&dl=0",
            "https://www.dropbox.com/scl/fi/x/s.csv?rlkey=k&dl=1",
        ),
        ("https://Files.Example.test:443/a.csv?x=1#y", "https://files.example.test/a.csv?x=1"),
    ],
)
def test_a_link_as_people_copy_it_becomes_the_address_of_the_rows(link: str, address: str) -> None:
    assert csv_address(link) == address


@pytest.mark.parametrize(
    "link",
    [
        "http://files.example.test/a.csv",
        "files.example.test/a.csv",
        "https://",
        "https://me:secret@files.example.test/a.csv",  # pragma: allowlist secret
        "https://files.example.test:8443/a.csv",
        "https://files.example.test:port/a.csv",
        "https://docs.google.com/document/d/abc/edit",
        "https://files.example.test/" + "a" * 2000,
    ],
)
def test_other_links_are_refused(link: str) -> None:
    with pytest.raises(SourceError):
        csv_address(link)


@pytest.fixture()
def web(monkeypatch) -> Callable[..., list[httpx.Request]]:
    def serve(handler, addresses: dict[str, list[str]] | None = None) -> list[httpx.Request]:
        seen: list[httpx.Request] = []

        def answer(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return handler(request)

        known = addresses or {}
        monkeypatch.setattr(fetch, "transport", httpx.MockTransport(answer))
        monkeypatch.setattr(fetch, "resolve", lambda host: known.get(host, ["93.184.216.34"]))
        return seen

    return serve


def _refusal(link: str = "https://files.example.test/a.csv") -> str:
    with pytest.raises(SourceError) as caught:
        fetch.read(link)
    return str(caught.value)


def test_it_connects_to_the_checked_address_under_the_name_of_the_link(web) -> None:
    seen = web(lambda r: httpx.Response(200, content=b"item,qty\n", headers=CSV))
    assert fetch.read("https://files.example.test/a.csv?k=1") == b"item,qty\n"
    [request] = seen
    assert str(request.url) == "https://93.184.216.34/a.csv?k=1"
    assert request.headers["host"] == "files.example.test"
    assert request.extensions["sni_hostname"] == "files.example.test"
    assert "cookie" not in request.headers and "authorization" not in request.headers


@pytest.mark.parametrize(
    "address",
    ["127.0.0.1", "10.0.0.5", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1",
     "0.0.0.0",  # noqa: S104
     "::1", "fd00::1", "fe80::1%eth0", "::ffff:127.0.0.1", "224.0.0.1"],
)  # fmt: skip
def test_a_name_that_stands_for_a_private_address_is_never_called(web, address: str) -> None:
    seen = web(lambda r: httpx.Response(200), {"files.example.test": ["93.184.216.34", address]})
    assert _refusal() == "That link does not lead to a public web address."
    assert seen == []


def test_each_redirect_is_checked_again(web) -> None:
    where = {"to": "https://inside.example.test/x"}
    seen = web(
        lambda r: httpx.Response(302, headers={"location": where["to"]}),
        {"inside.example.test": ["10.0.0.5"]},
    )
    assert "public web address" in _refusal() and len(seen) == 1
    where["to"] = "http://files.example.test/x"
    assert "not secure" in _refusal()
    where["to"] = "https://accounts.google.com/ServiceLogin"
    assert "Anyone with the link" in _refusal()
    where["to"] = "/again"
    assert "without end" in _refusal()


def test_what_is_no_sheet_is_said_plainly(web, monkeypatch) -> None:
    answers = {"next": httpx.Response(200)}
    web(lambda r: answers["next"])
    for status, words in ((401, "Anyone with the link"), (403, "Anyone with the link"),
                          (404, "error (404)"), (500, "error (500)")):  # fmt: skip
        answers["next"] = httpx.Response(status)
        assert words in _refusal()
    answers["next"] = httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"})
    assert "web page" in _refusal()
    monkeypatch.setattr(fetch, "MAX_BYTES", 10)
    answers["next"] = httpx.Response(200, content=b"x" * 11, headers=CSV)
    assert "larger" in _refusal()
    monkeypatch.setattr(fetch, "SECONDS", -1.0)
    answers["next"] = httpx.Response(200, content=b"x", headers=CSV)
    assert "too long" in _refusal()


def test_no_answer_and_no_such_name(web, monkeypatch) -> None:
    def broken(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    web(broken)
    assert "could not be opened" in _refusal()

    def unknown(host: str) -> list[str]:
        raise OSError("no such name")

    monkeypatch.setattr(fetch, "resolve", unknown)
    assert "not found" in _refusal()


def test_the_real_lookup_gives_addresses() -> None:
    assert set(fetch.lookup("localhost")) <= {"127.0.0.1", "::1"}
