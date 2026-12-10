"""``python -m app.worker`` must run the same module the handlers import."""

from __future__ import annotations

import runpy

import app.worker


def test_running_the_module_uses_the_imported_main(monkeypatch) -> None:
    started: list[bool] = []
    monkeypatch.setattr(app.worker, "main", lambda: started.append(True))
    runpy.run_module("app.worker", run_name="__main__")
    assert started == [True]
