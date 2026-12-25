"""Company documents from upload to a quoted answer, and who may see which, through the API."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.audit.recorder import entries_for_test
from app.documents.service import sweep_orphans
from app.documents.store import StoreError
from app.extraction import page_text
from app.knowledge import library
from app.platform.context import utc_now
from app.platform.db import Database
from app.platform.job_types import JobFailure
from app.platform.models import AppUser, Case, CompanyDocument, DocumentPassage, Workspace
from app.settings import Settings
from tests.u1.apihelp import build_pdf, signed_in
from tests.u1.factories import seed_reviewed_case

pytestmark = pytest.mark.db

RULE = "Incoming rod is inspected for hardness before it is released to the shop."


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    return signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")


@pytest.fixture()
def executive(env, settings: Settings, migrated_db: Database, tmp_path: Path):
    return signed_in(
        settings, migrated_db, tmp_path, "accounts@acme.example.test",
        role="accounts-executive", workspace_id=env[1],
    )[0]  # fmt: skip


def _add(client, title: str, lines: list[str], **fields: str):
    return client.post(
        "/v1/knowledge/documents",
        data={"title": title, "kind": "procedure", **fields},
        files={"file": ("sop.pdf", build_pdf(lines), "application/pdf")},
    )


def _listed(client, title: str) -> list[dict]:
    body = client.get("/v1/knowledge/documents").json()
    return [d for d in body["documents"] if d["title"] == title]


def _approved(client, title: str, lines: list[str], **fields: str) -> str:
    added = _add(client, title, lines, **fields)
    assert added.status_code == 201, added.text
    [waiting] = [d for d in _listed(client, title) if d["state"] == "waiting"]
    done = client.post(f"/v1/knowledge/documents/{waiting['documentId']}/approval")
    assert done.status_code == 200, done.text
    return waiting["documentId"]


def _search(client, question: str) -> dict:
    answer = client.post("/v1/knowledge/search", json={"question": question})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _titles(client, question: str) -> list[str]:
    return [d["title"] for d in _search(client, question)["documents"]]


def test_a_document_is_found_only_once_an_owner_approved_it(env) -> None:
    client, ws_id, db = env
    added = _add(client, "Incoming inspection", [RULE])
    assert added.status_code == 201, added.text
    [waiting] = added.json()["documents"]
    assert (waiting["state"], waiting["pageCount"], waiting["unreadPages"]) == ("waiting", 1, [])
    assert waiting["addedBy"] == "owner@acme.example.test"
    before = _search(client, "hardness of rods")
    assert before["documents"] == []
    assert before["searched"] == {"documents": 0, "unreadPages": 0, "resolutions": 0}

    url = f"/v1/knowledge/documents/{waiting['documentId']}"
    [listed] = client.post(f"{url}/approval").json()["documents"]
    assert (listed["state"], listed["approvedBy"]) == ("approved", "owner@acme.example.test")
    assert client.post(f"{url}/approval").status_code == 409
    [found] = _search(client, "Where are the rods inspected for hardness?")["documents"]
    assert (found["title"], found["page"]) == ("Incoming inspection", 1)
    assert found["approvedOn"] == listed["approvedOn"]
    assert "".join(p["text"] for p in found["quote"]) == RULE
    assert [p["text"] for p in found["quote"] if p["found"]] == ["rod", "inspected", "hardness"]

    file = client.get(f"{url}/file")
    assert (file.content, file.headers["cache-control"]) == (build_pdf([RULE]), "no-store")
    with db.begin() as s:
        actions = [e.action for e in entries_for_test(s, ws_id) if e.action.startswith("know")]
    assert sorted(actions) == [
        "knowledge-document-added", "knowledge-document-approved", "knowledge-document-viewed"
    ]  # fmt: skip


def test_nothing_relevant_is_said_and_the_missing_words_are_named(env) -> None:
    client, _, _ = env
    _approved(client, "Incoming inspection", [RULE])
    answer = _search(client, "forklift hardness licence")
    assert (answer["documents"], answer["resolutions"]) == ([], [])
    assert answer["notFound"] == ["forklift", "licence"]
    assert answer["searched"]["documents"] == 1
    refused = client.post("/v1/knowledge/search", json={"question": "what is the"})
    assert refused.status_code == 422


def test_the_title_counts_and_a_newer_document_takes_the_place_of_the_old(env) -> None:
    client, _, db = env
    old = _approved(client, "Leave policy", ["Twelve days a year."], kind="policy")
    assert _titles(client, "leave policy") == ["Leave policy"]
    _add(client, "LEAVE policy", ["Fifteen days a year."], kind="policy")
    [newer] = _listed(client, "LEAVE policy")
    assert newer["replacesCurrent"] is True
    assert "Twelve" in _search(client, "leave policy")["documents"][0]["quote"][0]["text"]
    client.post(f"/v1/knowledge/documents/{newer['documentId']}/approval")
    [found] = _search(client, "leave policy")["documents"]
    assert found["documentId"] == newer["documentId"]
    assert _listed(client, "Leave policy")[0]["state"] == "replaced"
    assert client.get(f"/v1/knowledge/documents/{old}/file").status_code == 200
    with db.begin() as s:
        assert s.get(CompanyDocument, old).removed_at is None


def test_an_owners_document_does_not_exist_for_anyone_else(env, executive) -> None:
    client, _, _ = env
    secret = _approved(client, "Salary bands", ["Salary bands by grade."], audience="owners")
    _approved(client, "Holiday list", ["Salary is paid on holidays."])
    assert _titles(client, "salary") == ["Salary bands", "Holiday list"]
    assert _titles(executive, "salary") == ["Holiday list"]
    assert _search(executive, "salary bands")["notFound"] == ["bands"]
    assert _search(executive, "salary")["searched"]["documents"] == 1
    assert _listed(executive, "Salary bands") == []
    assert executive.get(f"/v1/knowledge/documents/{secret}/file").status_code == 404
    assert _add(executive, "Mine", ["x y z"], audience="owners").status_code == 422


def test_anyone_may_add_but_only_an_owner_approves_and_removes(env, executive) -> None:
    client, _, _ = env
    body = _add(executive, "Packing steps", ["Wrap every gear in oil paper."]).json()
    assert (body["allowedActions"], body["audiences"]) == (["add"], ["everyone"])
    [document] = body["documents"]
    url = f"/v1/knowledge/documents/{document['documentId']}"
    assert executive.post(f"{url}/approval").status_code == 403
    assert executive.delete(url).status_code == 403
    owned = client.post(f"{url}/approval").json()
    assert owned["allowedActions"] == ["add", "approve", "remove"]
    assert _titles(executive, "oil paper") == ["Packing steps"]


def test_a_removed_document_leaves_no_text_or_file(env) -> None:
    client, _, db = env
    document_id = _approved(client, "Incoming inspection", [RULE])
    store = client.app.state.store
    # The clean-up of stray files knows that this one belongs to a document.
    assert sweep_orphans(db, store, now=lambda: utc_now() + timedelta(days=1)) == 0
    assert client.get(f"/v1/knowledge/documents/{document_id}/file").status_code == 200
    assert client.delete(f"/v1/knowledge/documents/{document_id}").json()["documents"] == []
    assert client.delete(f"/v1/knowledge/documents/{document_id}").status_code == 404
    assert client.get(f"/v1/knowledge/documents/{document_id}/file").status_code == 404
    assert _titles(client, "hardness") == []
    with db.begin() as s:
        assert s.execute(select(DocumentPassage)).first() is None
        assert s.get(CompanyDocument, document_id).removed_by is not None
    _approved(client, "Incoming inspection", [RULE])  # the same file may come back


def test_files_that_cannot_be_searched_are_refused_in_words(env, monkeypatch) -> None:
    client, _, _ = env

    def refused(answer) -> str:
        assert answer.status_code == 422, answer.text
        return answer.json()["error"]["message"]

    url = "/v1/knowledge/documents"
    data = {"title": "T", "kind": "other"}
    table = {"file": ("a.csv", b"a,b\n1,2\n")}
    assert "PDF, PNG or JPEG" in refused(client.post(url, data=data, files=table))
    assert refused(_add(client, " ", ["x"]))
    monkeypatch.setattr(page_text, "ocr_image", lambda _: "  ")
    assert "No text" in refused(_add(client, "Blank", []))
    assert _add(client, "One", ["A long enough line of text."]).status_code == 201
    again = _add(client, "Two", ["A long enough line of text."])
    assert again.json()["error"]["details"]["reason"] == "same_file"

    def fail(reason: str):
        def read(*_args: object) -> list[str]:
            raise JobFailure(reason)

        return read

    monkeypatch.setattr(library, "page_texts", fail("document_unreadable"))
    assert "up to 5 pages" in refused(_add(client, "Scan", ["another"]))
    monkeypatch.setattr(library, "page_texts", fail("ocr_unavailable"))
    assert _add(client, "Scan", ["another"]).status_code == 500
    monkeypatch.setattr(library, "MAX_PAGES", 0)
    assert "up to 0 pages" in refused(_add(client, "Long", ["another"]))


def test_pages_without_text_are_said_and_a_store_failure_saves_nothing(env, monkeypatch) -> None:
    client, _, _ = env
    monkeypatch.setattr(library, "page_texts", lambda *_: ["Gear teeth.", " ", "Bore size."])
    _approved(client, "Gear sheet", ["x"])
    [listed] = _listed(client, "Gear sheet")
    assert (listed["pageCount"], listed["unreadPages"]) == (3, [2])
    answer = _search(client, "bore")
    assert (answer["documents"][0]["page"], answer["searched"]["unreadPages"]) == (3, 1)

    def broken(*_args: object, **_more: object):
        raise StoreError("disk")

    monkeypatch.setattr("app.documents.store.LocalEncryptedStore.put", broken)
    assert _add(client, "Lost", ["y"]).status_code == 500
    assert _listed(client, "Lost") == []
    monkeypatch.setattr("app.documents.store.LocalEncryptedStore.get", broken)
    assert client.get(f"/v1/knowledge/documents/{listed['documentId']}/file").status_code == 500


def _resolved_case(env, note: str) -> str:
    client, ws_id, db = env
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalars().first()
        case_id = seed_reviewed_case(s, s.get(Workspace, ws_id), user).case_id
    assert client.post(f"/v1/cases/{case_id}/checks").status_code == 200
    [issue] = client.get(f"/v1/cases/{case_id}/exceptions").json()["items"]
    done = client.put(
        f"/v1/exceptions/{issue['exceptionId']}/resolution",
        json={"outcome": "buyer-accepted", "note": note},
    )
    assert done.status_code == 200, done.text
    return case_id


def test_a_past_resolution_is_found_by_its_note_and_opens_its_case(env) -> None:
    client, _, db = env
    case_id = _resolved_case(env, "Transporter weighed at the gate and the buyer signed.")
    [found] = _search(client, "transporter weighed")["resolutions"]
    assert (found["caseId"], found["outcome"]) == (case_id, "buyer-accepted")
    assert [p["text"] for p in found["note"] if p["found"]] == ["Transporter", "weighed"]
    assert "quantity" in "".join(p["text"] for p in found["issue"]).lower()
    assert _search(client, "buyer accepted transporter")["resolutions"]  # how it ended counts too
    with db.begin() as s:
        s.get(Case, case_id).deletion_status = "deleting"
    gone = _search(client, "transporter weighed")
    assert (gone["resolutions"], gone["searched"]["resolutions"]) == ([], 0)


def test_the_same_answer_after_a_second_check_run_counts_once(env) -> None:
    client, _, db = env
    case_id = _resolved_case(env, "Counted again at the dock.")
    with db.begin() as s:  # as after a value was corrected: the checks may run again
        s.get(Case, case_id).state = "ready-for-checks"
    assert client.post(f"/v1/cases/{case_id}/checks").status_code == 200
    for issue in client.get(f"/v1/cases/{case_id}/exceptions").json()["items"]:
        client.put(
            f"/v1/exceptions/{issue['exceptionId']}/resolution",
            json={"outcome": "buyer-accepted", "note": "Counted again at the dock."},
        )
    assert len(_search(client, "counted dock")["resolutions"]) == 1


def test_another_workspace_finds_nothing_and_queries_do_not_grow(
    env, settings, migrated_db, tmp_path
) -> None:
    client, _, db = env

    def queries() -> int:
        seen: list[str] = []
        listener = lambda *args: seen.append(args[2])  # noqa: E731
        event.listen(db.engine, "before_cursor_execute", listener)
        try:
            assert _titles(client, "hardness")
        finally:
            event.remove(db.engine, "before_cursor_execute", listener)
        return len(seen)

    first = _approved(client, "SOP 0", [RULE])
    few = queries()
    for n in range(1, 4):
        _approved(client, f"SOP {n}", [f"{RULE} {n}"])
    assert queries() == few
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    answer = _search(other, "hardness")
    assert (answer["documents"], answer["searched"]["documents"]) == ([], 0)
    url = f"/v1/knowledge/documents/{first}"
    assert other.get(f"{url}/file").status_code == 404
    assert other.post(f"{url}/approval").status_code == 404
    assert other.delete(url).status_code == 404
