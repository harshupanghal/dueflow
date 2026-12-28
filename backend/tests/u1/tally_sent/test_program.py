"""The program beside Tally, talking to a pretended Tally and a pretended DueFlow."""

from __future__ import annotations

import http.server
import json
import threading
from datetime import date

import pytest

from app.documents.tally import sales_orders
from app.imports.program import dueflow_tally as program
from app.imports.tally_router import PROGRAM
from tests.u1.tally.samples import entry, stock, voucher, vouchers

STOCK = stock(("ROD", "120 Kg"))


class Server:
    """Answers every request with what ``says`` returns for its path and body."""

    def __init__(self, says) -> None:
        heard = self.heard = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802 - the name http.server looks for
                body = self.rfile.read(int(self.headers["Content-Length"]))
                heard.append((self.path, self.headers.get("Authorization"), body))
                status, answer, *more = says(self.path, body)
                self.send_response(status)
                for name, value in more:
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, *_: object) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture()
def serve():
    running = []

    def start(says) -> Server:
        running.append(Server(says))
        return running[-1]

    yield start
    for server in running:
        server.close()


@pytest.fixture()
def settings(tmp_path, monkeypatch):
    file = tmp_path / "dueflow-tally.json"
    monkeypatch.setattr(program, "SETTINGS", file)
    return file


def _tally(_path: str, body: bytes):
    if b"DayBook" in body:
        sale = voucher(kind="Sales", party="Secret customer")
        return 200, vouchers(voucher(entry("ROD", "5 Kg")), sale)
    return 200, STOCK


def test_it_sends_stock_and_only_the_sales_orders(serve, settings, capsys) -> None:
    tally = serve(_tally)
    dueflow = serve(lambda *_: (201, b'{"rowCount": 1}'))
    known = {"server": f"http://127.0.0.1:{dueflow.port}", "key": "k.1"}
    settings.write_text(json.dumps(known))
    assert program.main(["--port", str(tally.port)]) == 0
    assert "Stock: 1 sent." in capsys.readouterr().out
    first, second = dueflow.heard
    assert first == ("/v1/tally/stock", "Bearer k.1", STOCK)
    assert second[0] == "/v1/tally/orders" and b"Secret customer" not in second[2]
    assert [o.party for o in sales_orders(second[2])] == ["Zenith"]


def test_it_asks_for_the_days_wanted_in_english_dates() -> None:
    asked = program.request_for("orders", date(2026, 3, 2), 30)
    assert '<SVFROMDATE TYPE="Date">31-Jan-2026<' in asked and ">2-Mar-2026<" in asked
    assert "Stock Item" in program.request_for("stock", date(2026, 3, 2), 30)


def test_the_first_run_asks_and_remembers(serve, settings, monkeypatch, capsys) -> None:
    dueflow = serve(lambda *_: (401, b'{"error": {"message": "This key is not valid any more."}}'))
    monkeypatch.setattr("builtins.input", lambda _: f"http://localhost:{dueflow.port}/")
    monkeypatch.setattr(program.getpass, "getpass", lambda _: " k.1 ")
    tally = serve(_tally)
    assert program.main(["--port", str(tally.port)]) == 1
    assert "not sent. This key is not valid any more." in capsys.readouterr().out
    assert json.loads(settings.read_text())["key"] == "k.1"
    assert settings.stat().st_mode & 0o077 == 0


@pytest.mark.parametrize("address", ["http://dueflow.example.com", "dueflow.example.com", ""])
def test_the_key_never_goes_out_unencrypted(settings, monkeypatch, address, capsys) -> None:
    monkeypatch.setattr("builtins.input", lambda _: address)
    assert program.main([]) == 1
    assert "https://" in capsys.readouterr().out


def test_the_key_does_not_follow_to_another_address(serve) -> None:
    other = serve(lambda *_: (201, b'{"rowCount": 1}'))
    away = ("Location", f"http://127.0.0.1:{other.port}/")
    dueflow = serve(lambda *_: (302, b"", away))
    with pytest.raises(program.Stop, match="error"):
        program.send(f"http://127.0.0.1:{dueflow.port}", "k", "stock", b"x")
    assert other.heard == []


def test_each_failure_is_said_in_words(serve, settings, capsys) -> None:
    gone = serve(_tally)
    gone.close()
    with pytest.raises(program.Stop, match="does not answer on port"):
        program.ask_tally(gone.port, "x")
    with pytest.raises(program.Stop, match="could not be reached"):
        program.send(f"http://127.0.0.1:{gone.port}", "k", "stock", b"x")
    odd = serve(lambda *_: (200, b"<html>"))
    with pytest.raises(program.Stop, match="does not answer like DueFlow"):
        program.send(f"http://127.0.0.1:{odd.port}", "k", "stock", b"x")
    with pytest.raises(program.Stop, match="no sales orders"):
        program.only_orders(vouchers(voucher(kind="Sales")))
    with pytest.raises(program.Stop, match="could not be read"):
        program.only_orders(b"\xff<VOUCHER>")
    settings.write_text("{")
    assert program.main([]) == 1
    assert "--setup" in capsys.readouterr().out


def test_an_answer_that_is_too_large_is_refused(serve, monkeypatch) -> None:
    monkeypatch.setattr(program, "MOST", 10)
    tally = serve(_tally)
    with pytest.raises(program.Stop, match="larger than 10 MB"):
        program.ask_tally(tally.port, "x")


def test_the_file_people_download_is_this_one() -> None:
    assert PROGRAM.read_text().startswith('"""Sends the stock')
