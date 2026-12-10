"""Buyer replies: saved first, suggested by AI only when it is on, confirmed by a person."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text

from app.extraction.handler import build_handlers
from app.extraction.provider import RecordedExtractor
from app.platform.db import Database
from app.settings import Settings
from app.worker import Worker
from tests.u1.apihelp import new_case, signed_in

REPLY = "We can only accept 100 units. Please send a corrected invoice."


@pytest.fixture
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, _, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    return client, db, settings, tmp_path


def turn_ai_on(client: Any) -> None:
    client.put("/v1/workspace/ai-processing", json={"enabled": True, "consentNoticeVersion": "v2"})


def work(db: Database, settings: Settings, responses: dict[str, Any]) -> None:
    worker = Worker(db, build_handlers(settings, db, RecordedExtractor(responses)), "t")
    worker.tick()
    worker.drain()


def add(client: Any, cid: str, body: str = REPLY) -> Any:
    return client.post(f"/v1/cases/{cid}/replies", json={"text": body})


def test_with_ai_off_there_is_no_job_and_a_person_classifies(env) -> None:
    client, _, _, _ = env
    cid = new_case(client)["caseId"]
    made = add(client, cid)
    assert made.status_code == 201 and made.json()["job"] is None
    reply = made.json()["reply"]
    assert reply["classificationStatus"] == "none" and reply["classification"] is None
    saved = client.put(
        f"/v1/replies/{reply['replyId']}/classification",
        json={"classification": "correction-request"},
    )
    assert saved.json()["classificationStatus"] == "confirmed"
    kinds = [e["kind"] for e in client.get(f"/v1/cases/{cid}/timeline").json()["items"]]
    assert kinds[-2:] == ["reply", "classification"]


def test_ai_suggests_and_the_timeline_waits_for_confirmation(env) -> None:
    client, db, settings, _ = env
    turn_ai_on(client)
    cid = new_case(client)["caseId"]
    made = add(client, cid).json()
    assert made["job"]["status"] == "queued"
    work(db, settings, {"reply": {"classification": "correction-request"}})
    (reply,) = client.get(f"/v1/cases/{cid}/replies").json()["items"]
    assert (reply["classificationStatus"], reply["classification"]) == (
        "proposed",
        "correction-request",
    )
    kinds = [e["kind"] for e in client.get(f"/v1/cases/{cid}/timeline").json()["items"]]
    assert "classification" not in kinds
    one = client.get(f"/v1/cases/{cid}/replies/{reply['replyId']}")
    assert one.json() == reply


@pytest.mark.parametrize("responses", [{}, {"reply": {"classification": "pay-now"}}])
def test_a_failed_or_unknown_answer_is_unavailable(env, responses) -> None:
    client, db, settings, _ = env
    turn_ai_on(client)
    cid = new_case(client)["caseId"]
    job = add(client, cid).json()["job"]
    work(db, settings, responses)
    (reply,) = client.get(f"/v1/cases/{cid}/replies").json()["items"]
    assert reply["classificationStatus"] == "unavailable" and reply["classification"] is None
    assert client.get(f"/v1/jobs/{job['jobId']}").json()["status"] == "failed"


def test_ai_turned_off_before_the_job_runs_sends_nothing(env) -> None:
    client, db, settings, _ = env
    turn_ai_on(client)
    cid = new_case(client)["caseId"]
    job = add(client, cid).json()["job"]
    client.put("/v1/workspace/ai-processing", json={"enabled": False})
    work(db, settings, {"reply": {"classification": "acceptance"}})
    assert client.get(f"/v1/jobs/{job['jobId']}").json()["failureReason"] == "ai_processing_off"


def test_bad_input_and_other_workspaces_are_refused(env) -> None:
    client, db, settings, tmp_path = env
    cid = new_case(client)["caseId"]
    assert add(client, cid, "   ").status_code == 422
    assert add(client, cid, "x" * 5001).status_code == 422
    rid = add(client, cid).json()["reply"]["replyId"]
    wrong = client.put(f"/v1/replies/{rid}/classification", json={"classification": "nope"})
    assert wrong.status_code == 422
    other_case = new_case(client, "PO-200")["caseId"]
    assert client.get(f"/v1/cases/{other_case}/replies/{rid}").status_code == 404
    other, _, _ = signed_in(settings, db, tmp_path, "o@other.example.test", "Other")
    assert other.get(f"/v1/cases/{cid}/replies").status_code == 404
    assert add(other, cid).status_code == 404
    changed = other.put(f"/v1/replies/{rid}/classification", json={"classification": "other"})
    assert changed.status_code == 404
