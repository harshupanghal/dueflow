"""Sends the stock and the sales orders of Tally to DueFlow.

Runs on the computer where Tally runs, with Python 3.9 or newer and nothing else. It asks Tally on
this computer, sends the stock and the sales orders to your DueFlow, no other vouchers, and ends.
It opens nothing to the internet, changes nothing in Tally, and nothing is added in DueFlow until
somebody there chooses it.

    python dueflow_tally.py            send now (asks for the address and the key the first time)
    python dueflow_tally.py --setup    ask for them again

Tally has to be open with your company loaded, and its connectivity has to be on: in TallyPrime,
Help (F1), Settings, Connectivity, "TallyPrime acts as" Both (or Server), port 9000. To send every
day, let the Windows Task Scheduler run this file.
"""

from __future__ import annotations

import argparse
import getpass
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

SETTINGS = Path(__file__).with_name("dueflow-tally.json")
SECONDS = 120
MOST = 10 * 1024 * 1024
HERE = ("localhost", "127.0.0.1")

# Both only ask Tally for something, in the way its developer reference describes.
STOCK = """<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST>
<TYPE>Collection</TYPE><ID>DueFlow Stock Items</ID></HEADER><BODY><DESC><STATICVARIABLES>
<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT></STATICVARIABLES><TDL><TDLMESSAGE>
<COLLECTION NAME="DueFlow Stock Items" ISINITIALIZE="Yes"><TYPE>Stock Item</TYPE>
<NATIVEMETHOD>Name</NATIVEMETHOD><NATIVEMETHOD>ClosingBalance</NATIVEMETHOD></COLLECTION>
</TDLMESSAGE></TDL></DESC></BODY></ENVELOPE>"""
ORDERS = """<ENVELOPE><HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST>
<TYPE>Data</TYPE><ID>DayBook</ID></HEADER><BODY><DESC><STATICVARIABLES>
<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT><SVFROMDATE TYPE="Date">{first}</SVFROMDATE>
<SVTODATE TYPE="Date">{last}</SVTODATE></STATICVARIABLES></DESC></BODY></ENVELOPE>"""
VOUCHER = re.compile(r"<VOUCHER\b.*?</VOUCHER>", re.DOTALL | re.IGNORECASE)
SALES_ORDER = re.compile(
    r"<VOUCHERTYPENAME[^>]*>[^<]*sales\s+order[^<]*</|VCHTYPE=\"[^\"]*sales\s+order", re.IGNORECASE
)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class Stop(Exception):
    """Says in words why nothing was sent."""


class _StayHere(urllib.request.HTTPRedirectHandler):
    """The key goes to the address that was typed, and to no other."""

    def redirect_request(self, *_: object) -> None:
        return None


def _day(day: date) -> str:
    return f"{day.day}-{MONTHS[day.month - 1]}-{day.year}"  # the same on every Windows language


def request_for(kind: str, today: date, days: int) -> str:
    """For orders the day book is asked for: DueFlow reads only the sales orders in it."""
    if kind == "stock":
        return STOCK
    return ORDERS.format(first=_day(today - timedelta(days=days)), last=_day(today))


def checked_address(text: str) -> str:
    address = urllib.parse.urlsplit(text.strip().rstrip("/"))
    if address.scheme == "https" and address.hostname:
        return f"https://{address.netloc}"
    if address.scheme == "http" and address.hostname in HERE:
        return f"http://{address.netloc}"
    raise Stop("The address of DueFlow has to begin with https://")


def _call(request: urllib.request.Request, *handlers: urllib.request.BaseHandler) -> bytes:
    with urllib.request.build_opener(*handlers).open(request, timeout=SECONDS) as answer:
        body: bytes = answer.read(MOST + 1)
    if len(body) > MOST:
        raise Stop("The answer is larger than 10 MB. Send fewer days: --days 7")
    return body


def ask_tally(port: int, wanted: str) -> bytes:
    request = urllib.request.Request(  # noqa: S310 - always this computer
        f"http://127.0.0.1:{port}", wanted.encode(), {"Content-Type": "text/xml; charset=utf-8"}
    )
    try:
        return _call(request, urllib.request.ProxyHandler({}))
    except OSError as problem:
        raise Stop(
            f"Tally does not answer on port {port}. Is it open, and is its connectivity on?"
        ) from problem


def only_orders(answer: bytes) -> bytes:
    """The day book holds every voucher of those days. Only sales orders leave this computer."""
    utf16 = answer.startswith((b"\xff\xfe", b"\xfe\xff"))
    try:
        text = answer.decode("utf-16" if utf16 else "utf-8")
    except UnicodeDecodeError as problem:
        raise Stop("The answer of Tally could not be read.") from problem
    found = [v for v in VOUCHER.findall(text) if SALES_ORDER.search(v)]
    if not found:
        raise Stop("Tally has no sales orders in these days.")
    return f"<ENVELOPE>{''.join(found)}</ENVELOPE>".encode()


def _words(problem: urllib.error.HTTPError) -> str:
    try:
        return str(json.loads(problem.read(100_000))["error"]["message"])
    except (ValueError, KeyError, TypeError, OSError):
        return f"DueFlow answered with an error ({problem.code})."


def send(server: str, key: str, kind: str, data: bytes) -> int:
    request = urllib.request.Request(  # noqa: S310 - https, or this computer: checked_address
        f"{server}/v1/tally/{kind}",
        data,
        {"Authorization": f"Bearer {key}", "Content-Type": "application/octet-stream"},
    )
    try:
        return int(json.loads(_call(request, _StayHere()))["rowCount"])
    except urllib.error.HTTPError as problem:
        raise Stop(_words(problem)) from problem
    except (ValueError, KeyError, TypeError) as problem:
        raise Stop("That address does not answer like DueFlow. Run it with --setup.") from problem
    except OSError as problem:
        raise Stop("DueFlow could not be reached. Is this computer online?") from problem


def set_up() -> dict[str, str]:
    server = checked_address(input("Address of your DueFlow (https://...): "))
    key = getpass.getpass("Key from DueFlow (it does not show while you paste): ").strip()
    found = {"server": server, "key": key}
    SETTINGS.touch(mode=0o600)
    SETTINGS.write_text(json.dumps(found, indent=2))
    print(f"Saved in {SETTINGS.name}. Whoever can read that file can send to your DueFlow.")
    return found


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Sends Tally stock and sales orders to DueFlow.")
    parser.add_argument("--setup", action="store_true", help="ask for the address and key again")
    parser.add_argument("--port", type=int, default=9000, help="the port Tally answers on")
    parser.add_argument("--days", type=int, default=30, help="how many days of sales orders")
    chosen = parser.parse_args(arguments)
    try:
        known = json.loads(SETTINGS.read_text()) if SETTINGS.exists() and not chosen.setup else None
        known = known or set_up()
        server, key = checked_address(known["server"]), known["key"]
    except Stop as problem:
        print(problem)
        return 1
    except (ValueError, KeyError, TypeError):
        print(f"{SETTINGS.name} cannot be read. Run it with --setup.")
        return 1
    failed = 0
    for kind, name in (("stock", "Stock"), ("orders", "Sales orders")):
        try:
            answer = ask_tally(chosen.port, request_for(kind, date.today(), chosen.days))
            answer = only_orders(answer) if kind == "orders" else answer
            print(f"{name}: {send(server, key, kind, answer)} sent.")
        except Stop as problem:
            print(f"{name}: not sent. {problem}")
            failed = 1
    return failed


if __name__ == "__main__":
    sys.exit(main())
