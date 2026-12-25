"""Required records, case documents and the exception pack, through the API."""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.audit.recorder import entries_for_test
from app.documents.service import sweep_orphans
from app.documents.store import StoreError
from app.platform.context import new_id, utc_now
from app.platform.db import Database
from app.platform.models import AppUser, Case, ConfirmedValue, RecordCopy, Workspace
from app.rules.dates import india_today
from app.settings import Settings
from tests.u1.apihelp import build_pdf, extracted_case, new_case, signed_in
from tests.u1.factories import seed_reviewed_case

pytestmark = pytest.mark.db

TODAY = india_today(utc_now())
TYPES = ["po", "invoice", "delivery-evidence", "buyer-receipt"]


def _day(offset: int) -> str:
    return (TODAY + timedelta(days=offset)).isoformat()


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    return signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")


def _require(client, name: str, vendor: str = "", remind: int = 30):
    body = {"name": name, "vendorName": vendor, "remindDays": remind}
    return client.post("/v1/compliance/records", json=body)


def _required_id(client, name: str, vendor: str = "") -> str:
    made = _require(client, name, vendor)
    assert made.status_code == 201, made.text
    return next(r["requiredId"] for r in made.json()["records"] if r["name"] == name)


def _copy(client, required_id: str, text_: str = "Certificate", **fields):
    return client.post(
        f"/v1/compliance/records/{required_id}/copies",
        data=fields,
        files={"file": ("licence.pdf", build_pdf([text_]), "application/pdf")},
    )


def _record(client, name: str) -> dict:
    return next(
        r for r in client.get("/v1/compliance/records").json()["records"] if r["name"] == name
    )


def _set(db: Database, ws_id: str, case_id: str, status: str = "confirmed", **values: str) -> None:
    """Values as if read from the documents; ``po__poDate`` stands for ``po.poDate``."""
    with db.begin() as s:
        user = s.execute(text("select user_id from app_user limit 1")).scalar_one()
        by_person = status == "confirmed"
        for key, value in values.items():
            s.add(
                ConfirmedValue(
                    confirmed_value_id=new_id(), workspace_id=ws_id, case_id=case_id,
                    field_key=key.replace("__", "."), money_affecting=False, current_value=value,
                    original_value=None, status=status, confirmed_by=user if by_person else None,
                    confirmed_at=utc_now() if by_person else None,
                )
            )  # fmt: skip


def _upload(client, case_id: str, kind: str, text_: str) -> None:
    sent = client.post(
        f"/v1/cases/{case_id}/documents",
        files=[("files", (f"{kind}.pdf", build_pdf([text_]), "application/pdf"))],
        data={"documentType": kind},
    )
    assert sent.json()["accepted"], sent.text


def _case(client, case_id: str, **period: str) -> dict:
    found = client.get("/v1/compliance/cases", params=period).json()["cases"]
    return next(c for c in found if c["caseId"] == case_id)


def test_a_required_record_is_missing_until_a_copy_and_is_followed_to_its_end(env) -> None:
    client, ws_id, db = env
    licence = _required_id(client, "Factory licence")
    assert _record(client, "Factory licence")["status"] == "missing"

    soon = _copy(client, licence, "2025", number=" FL  12 ", validFrom=_day(-300), expiresOn=_day(20))  # fmt: skip
    assert soon.status_code == 201, soon.text
    [row] = soon.json()["records"]
    assert (row["status"], row["on"], row["days"]) == ("expiring", _day(20), 20)
    [copy] = row["copies"]
    assert (copy["fileName"], copy["number"], copy["noExpiry"]) == ("licence.pdf", "FL 12", False)

    # The renewal, in hand before the old one ends, moves the end.
    [row] = _copy(client, licence, "2026", validFrom=_day(21), expiresOn=_day(385)).json()["records"]  # fmt: skip
    assert (row["status"], row["on"], len(row["copies"])) == ("valid", _day(385), 2)

    original = client.get(f"/v1/compliance/copies/{copy['copyId']}/file")
    assert original.status_code == 200
    assert original.content.startswith(b"%PDF-")
    assert "licence.pdf" in original.headers["content-disposition"]
    with db.begin() as s:
        actions = [e.action for e in entries_for_test(s, ws_id)]
    assert [a for a in actions if a.startswith("record-")] == [
        "record-required", "record-copy-added", "record-copy-added", "record-copy-viewed",
    ]  # fmt: skip


def test_records_that_need_work_come_first_and_an_unrecorded_end_is_said(env) -> None:
    client, _, _ = env
    ids = {n: _required_id(client, n) for n in ("Lasting", "Undated", "Ended", "Absent")}
    ids["Test report"] = _required_id(client, "Test report", "Steelco")
    _copy(client, ids["Lasting"], noExpiry="true")
    _copy(client, ids["Undated"])
    _copy(client, ids["Ended"], expiresOn=_day(-3))
    _copy(client, ids["Test report"], validFrom=_day(4), expiresOn=_day(50))
    rows = client.get("/v1/compliance/records").json()["records"]
    assert [(r["name"], r["vendorName"], r["status"], r["days"]) for r in rows] == [
        ("Absent", None, "missing", None),
        ("Ended", None, "expired", -3),
        ("Test report", "Steelco", "not-started", 4),
        ("Undated", None, "unknown", None),
        ("Lasting", None, "valid", None),
    ]


def test_refused_records_and_copies_say_which_field_is_wrong(env) -> None:
    client, _, _ = env
    licence = _required_id(client, "Licence")
    again = _require(client, " LICENCE ")
    assert (again.status_code, again.json()["error"]["details"]["reason"]) == (
        409,
        "already_listed",
    )
    assert _require(client, "Licence", "Steelco").status_code == 201  # another holder
    assert _require(client, "").status_code == 422
    assert _require(client, "Other", remind=0).status_code == 422

    def refused(**fields) -> list[str]:
        answer = _copy(client, licence, **fields)
        assert answer.status_code == 422, answer.text
        return answer.json()["error"]["details"]["fields"]

    assert refused(expiresOn="soon") == ["expiresOn"]
    assert refused(validFrom="2026-02-30") == ["validFrom"]
    assert refused(expiresOn=_day(1), noExpiry="true") == ["expiresOn"]
    assert refused(validFrom=_day(2), expiresOn=_day(1)) == ["expiresOn"]
    assert refused(number="9" * 61) == ["number"]
    for name, data in (("a.pdf", b""), ("a.csv", b"item,quantity\nROD,1\n"), ("a.exe", b"MZ")):
        sent = client.post(
            f"/v1/compliance/records/{licence}/copies", files={"file": (name, data, "text/plain")}
        )
        assert sent.status_code == 422, name
    assert _copy(client, licence).status_code == 201
    same = _copy(client, licence, number="other")
    assert (same.status_code, same.json()["error"]["details"]["reason"]) == (409, "same_file")
    held = {
        r["vendorName"]: len(r["copies"])
        for r in client.get("/v1/compliance/records").json()["records"]
    }
    assert held == {None: 1, "Steelco": 0}


def test_removing_a_copy_or_a_record_deletes_the_file_and_keeps_who_did_it(env) -> None:
    client, _, db = env
    store = client.app.state.store
    licence = _required_id(client, "Licence")
    _copy(client, licence, "one")
    [row] = _copy(client, licence, "two").json()["records"]
    first, second = (c["copyId"] for c in row["copies"])
    # The clean-up of stray files knows that these belong to a record.
    assert sweep_orphans(db, store, now=lambda: utc_now() + timedelta(days=1)) == 0
    assert len(list(store.entries())) == 2

    [row] = client.delete(f"/v1/compliance/copies/{first}").json()["records"]
    assert [c["copyId"] for c in row["copies"]] == [second]
    assert client.delete(f"/v1/compliance/copies/{first}").status_code == 409
    assert client.get(f"/v1/compliance/copies/{first}/file").status_code == 409
    assert len(list(store.entries())) == 1

    assert client.delete(f"/v1/compliance/records/{licence}").json()["records"] == []
    assert client.delete(f"/v1/compliance/records/{licence}").status_code == 409
    assert _copy(client, licence).status_code == 409
    assert list(store.entries()) == []
    with db.begin() as s:
        assert all(c.removed_by and c.removed_at for c in s.execute(select(RecordCopy)).scalars())
    assert _require(client, "Licence").status_code == 201  # it can be listed again


def test_case_documents_are_judged_by_what_the_workspace_chose(env) -> None:
    client, ws_id, db = env
    case_id = new_case(client, "PO-7")["caseId"]
    before = client.get("/v1/compliance/cases").json()
    assert (before["chosen"], before["requiredDocuments"]) == (False, TYPES)
    assert [f["text"] for f in before["cases"][0]["findings"]] == [
        "No purchase order in the case", "No invoice in the case", "No delivery proof in the case",
        "No buyer's goods receipt in the case",
    ]  # fmt: skip
    chosen = client.put("/v1/compliance/case-documents", json={"documents": ["invoice"]})
    assert chosen.status_code == 204, chosen.text
    after = client.get("/v1/compliance/cases").json()
    assert (after["chosen"], after["requiredDocuments"]) == (True, ["invoice"])
    assert [f["kind"] for f in _case(client, case_id)["findings"]] == ["missing-document"]
    bad = client.put("/v1/compliance/case-documents", json={"documents": ["tax-return"]})
    assert bad.status_code == 422

    _upload(client, case_id, "invoice", "Invoice")
    assert _case(client, case_id)["unread"] == [
        "PO number on the invoice", "number on the invoice", "date of the invoice",
    ]  # fmt: skip
    _set(db, ws_id, case_id, invoice__invoiceNumber="1", invoice__invoiceDate=_day(-1))
    _set(db, ws_id, case_id, "unconfirmed", invoice__poReference="PO-8")
    assert _case(client, case_id)["findings"] == [
        {
            "kind": "reference-differs",
            "text": "The PO number on the invoice is PO-8; the case says PO-7",
            "otherCaseId": None,
            "unconfirmed": True,
        }
    ]


def test_the_period_uses_the_invoice_date_and_keeps_cases_without_one(env) -> None:
    client, ws_id, db = env
    old, new, undated = (new_case(client, po)["caseId"] for po in ("A", "B", "C"))
    _set(db, ws_id, old, invoice__invoiceDate="2025-05-01", invoice__invoiceNumber="INV-1")
    _set(db, ws_id, new, invoice__invoiceDate="2026-01-10", invoice__invoiceNumber="INV - 1")
    everything = client.get("/v1/compliance/cases").json()
    assert (everything["caseCount"], everything["undatedCount"]) == (3, 1)

    january = {"from": "2026-01-01", "to": "2026-01-31"}
    body = client.get("/v1/compliance/cases", params=january).json()
    assert {c["caseId"] for c in body["cases"]} == {new, undated}
    assert (body["caseCount"], body["undatedCount"]) == (2, 1)
    # The number is used twice even though the other case is outside the period.
    [reused] = [f for f in _case(client, new, **january)["findings"] if f["otherCaseId"]]
    assert reused["otherCaseId"] == old
    assert reused["text"] == "Invoice number INV - 1 is also on case C-0001"
    for wrong in ({"from": "x"}, {"from": "2026-02-01", "to": "2026-01-01"}):
        assert client.get("/v1/compliance/cases", params=wrong).status_code == 422
        assert client.get("/v1/compliance/pack", params=wrong).status_code == 422


def _read(pack: zipfile.ZipFile, name: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(pack.read(name).decode("utf-8-sig"))))


def test_the_pack_holds_lists_and_the_originals_of_cases_to_look_at(
    env, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, ws_id, db = env
    extracted_case(client, db, settings)
    clean = new_case(client, "=1+1")["caseId"]
    _required_id(client, "Licence")
    client.put("/v1/compliance/case-documents", json={"documents": ["delivery-evidence"]})
    _upload(client, clean, "delivery-evidence", "Challan")
    answer = client.get("/v1/compliance/pack")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(answer.content)) as pack:
        assert set(pack.namelist()) == {
            "README.txt", "cases.csv", "findings.csv", "records.csv", "files.csv",
            "documents/C-0001/po - po.pdf", "documents/C-0001/invoice - invoice.pdf",
        }  # fmt: skip
        assert pack.read("documents/C-0001/po - po.pdf").startswith(b"%PDF-")
        cases = {c["Case"]: c for c in _read(pack, "cases.csv")}
        assert cases["C-0002"]["PO number"] == "'=1+1"  # never run as a formula
        assert cases["C-0001"]["Documents missing"] == "delivery proof"
        assert cases["C-0001"]["Invoice total"] == "not confirmed"  # AI read it, nobody confirmed
        findings = _read(pack, "findings.csv")
        assert "No delivery proof in the case" in {f["What"] for f in findings}
        assert _read(pack, "records.csv")[0]["Standing"] == "no copy"
        assert "not tax or legal" in " ".join(pack.read("README.txt").decode().split())
    with db.begin() as s:
        actions = [e.action for e in entries_for_test(s, ws_id)]
    assert (actions.count("pack-downloaded"), actions.count("document-viewed")) == (1, 2)

    # A file too large for the pack, or one that cannot be read, is named rather than left out.
    monkeypatch.setattr("app.compliance.pack.MAX_ORIGINALS_BYTES", 10)
    with zipfile.ZipFile(io.BytesIO(client.get("/v1/compliance/pack").content)) as pack:
        assert {f["Where"] for f in _read(pack, "files.csv")} == {
            "not in the pack: it would be too large"
        }
    monkeypatch.undo()

    def broken(*_: object) -> bytes:
        raise StoreError("gone")

    monkeypatch.setattr(client.app.state.store, "get", broken)
    with zipfile.ZipFile(io.BytesIO(client.get("/v1/compliance/pack").content)) as pack:
        assert {f["Where"] for f in _read(pack, "files.csv")} == {
            "not in the pack: the file could not be read"
        }


def test_the_pack_carries_the_outcome_of_invoice_checks(env) -> None:
    client, ws_id, db = env
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalar_one()
        case_id = seed_reviewed_case(s, s.get(Workspace, ws_id), user).case_id
    assert client.post(f"/v1/cases/{case_id}/checks").status_code == 200
    with db.begin() as s:  # as after a changed value
        s.get(Case, case_id).state = "ready-for-checks"
    assert client.post(f"/v1/cases/{case_id}/checks").status_code == 200
    # Both runs found the same difference; only the last run counts.
    assert _case(client, case_id)["openExceptions"] == 1
    with zipfile.ZipFile(io.BytesIO(client.get("/v1/compliance/pack").content)) as pack:
        [check] = [f for f in _read(pack, "findings.csv") if f["Found by"] == "Invoice check"]
    assert check["Status"] == "open"
    assert ": " in check["Values compared"]


def test_another_workspace_sees_and_changes_nothing(env, settings, migrated_db, tmp_path) -> None:
    client, _, db = env
    licence = _required_id(client, "Licence")
    [row] = _copy(client, licence).json()["records"]
    copy_id = row["copies"][0]["copyId"]
    new_case(client, "PO-1")
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    assert other.get("/v1/compliance/records").json()["records"] == []
    assert other.get("/v1/compliance/cases").json()["caseCount"] == 0
    assert _copy(other, licence).status_code == 404
    assert other.delete(f"/v1/compliance/records/{licence}").status_code == 404
    assert other.delete(f"/v1/compliance/copies/{copy_id}").status_code == 404
    assert other.get(f"/v1/compliance/copies/{copy_id}/file").status_code == 404
    with zipfile.ZipFile(io.BytesIO(other.get("/v1/compliance/pack").content)) as pack:
        assert _read(pack, "cases.csv") == []
    assert len(_record(client, "Licence")["copies"]) == 1


def test_a_case_being_deleted_is_left_out_and_queries_do_not_grow(env) -> None:
    client, _, db = env

    def queries() -> int:
        seen: list[str] = []
        listener = lambda *args: seen.append(args[2])  # noqa: E731
        event.listen(db.engine, "before_cursor_execute", listener)
        try:
            client.get("/v1/compliance/cases")
            client.get("/v1/compliance/records")
        finally:
            event.remove(db.engine, "before_cursor_execute", listener)
        return len(seen)

    gone = new_case(client, "P0")["caseId"]
    few = queries()
    for n in range(4):
        new_case(client, f"P{n + 1}")
        _copy(client, _required_id(client, f"R{n}"), str(n))
    assert queries() == few
    with db.begin() as s:
        s.get(Case, gone).deletion_status = "deleting"
    listed = client.get("/v1/compliance/cases").json()
    assert gone not in {c["caseId"] for c in listed["cases"]}
    assert listed["caseCount"] == 4
