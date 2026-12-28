"""A made-up Zoho Books that answers over httpx.MockTransport. Every name in it is invented."""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any
from urllib.parse import parse_qs, urlparse

import httpx

from tests.u1.apihelp import INVOICE_LINES, build_pdf

PEOPLE = [
    {"first_name": "Second", "last_name": "Person", "email": "second@kaveri.example.test"},
    {
        "first_name": "Asha",
        "last_name": "Rao",
        "email": "Asha@Kaveri.example.test",
        "is_primary_contact": True,
    },
]


class FakeZoho:
    def __init__(self) -> None:
        self.asked: list[httpx.Request] = []
        self.status = 200  # what the data side answers with
        self.sign_in: dict[str, Any] = {
            "access_token": "short-1",
            "refresh_token": "lasting-1",
            "expires_in": 3600,
        }
        self.organisations = [
            {"organization_id": "11", "name": "Vayuna Test Works"},
            {"organization_id": "12", "name": "Second Company"},
        ]
        self.lists: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.records: dict[str, dict[str, Any]] = {}
        self.pdf = build_pdf(INVOICE_LINES)
        self.page_size = 200

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        host, path = request.url.host, request.url.path
        if host.startswith("accounts."):
            if path.endswith("/revoke"):
                return httpx.Response(200, json={"status": "success"})
            return httpx.Response(200, json=self.sign_in)
        assert request.method == "GET", "DueFlow only reads"
        assert path.startswith("/books/v3/")
        if self.status != 200:
            return httpx.Response(self.status, json={"message": "secret words of Zoho"})
        return self._data(path.removeprefix("/books/v3/"), dict(request.url.params))

    def _data(self, path: str, query: dict[str, str]) -> httpx.Response:
        if path == "organizations":
            return httpx.Response(200, json={"organizations": self.organisations})
        assert query["organization_id"] in ("11", "12")
        if path in self.records:
            if query.get("accept") == "pdf":
                return httpx.Response(200, content=self.pdf)
            key = {"salesorders": "salesorder", "contacts": "contact", "invoices": "invoice"}
            return httpx.Response(200, json={key[path.split("/")[0]]: self.records[path]})
        if "/" in path:
            return httpx.Response(404, json={})
        first = (int(query["page"]) - 1) * self.page_size
        rows = self.lists[path]
        more = len(rows) > first + self.page_size
        found = {
            path: rows[first : first + self.page_size],
            "page_context": {"has_more_page": more},
        }
        return httpx.Response(200, content=json.dumps(found))

    def forms(self) -> list[dict[str, str]]:
        """What was sent to the sign-in side."""
        return [
            {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
            for r in self.asked
            if r.url.path.endswith("/token")
        ]


def connect(client: Any, location: str = "in") -> httpx.Response:
    """Sign in at the made-up Zoho as a browser would."""
    page = client.post("/v1/connections/zoho/sign-in").json()["url"]
    state = parse_qs(urlparse(page).query)["state"][0]
    body = {"code": "code-1", "state": state, "location": location}
    return client.post("/v1/connections/zoho", json=body)
