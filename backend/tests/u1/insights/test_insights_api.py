"""What waits for a person and what the history shows, through the API, from every module."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import event, select, text

from app.platform.db import Database
from app.platform.models import AppUser, Case, CaseException, Workspace
from app.settings import Settings
from tests.u1.apihelp import signed_in
from tests.u1.compliance.test_compliance_api import _copy, _required_id, _set, _upload
from tests.u1.factories import seed_reviewed_case
from tests.u1.fulfilment.test_orders_api import _add, _day, _dispatch, _materials
from tests.u1.fulfilment.test_orders_api import _purchase_order as _buy
from tests.u1.payments.test_payments_api import _upload as _statement
from tests.u1.procurement.test_procurement_api import _order as _place
from tests.u1.procurement.test_procurement_api import _purchase, _quote

pytestmark = pytest.mark.db


@pytest.fixture()
def env(settings: Settings, migrated_db: Database, tmp_path: Path):
    with migrated_db.begin() as s:
        s.execute(text("truncate workspace, rate_counter cascade"))
    client, ws_id, db = signed_in(settings, migrated_db, tmp_path, "owner@acme.example.test")
    buyer = client.post("/v1/buyers", json={"name": "Zenith"}).json()["buyerId"]
    return client, ws_id, db, buyer


def _inbox(client) -> dict:
    answer = client.get("/v1/insights/inbox")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _patterns(client) -> dict:
    answer = client.get("/v1/insights/patterns")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _case(env, invoice: str, total: str | None = None, days: int = -30, po: str = "", **values):
    client, ws_id, db, buyer = env
    body = {"buyerId": buyer, "poReference": po or f"PO-{invoice}", "invoiceNumber": invoice}
    case_id = client.post("/v1/cases", json=body).json()["caseId"]
    if total:
        values |= {"invoice__invoiceTotal": total, "invoice__invoiceDate": _day(days)}
    _set(db, ws_id, case_id, **values)
    return case_id


def _receive(client, *rows: str) -> None:
    data = "\n".join(["Date,Narration,Debit,Credit", *rows]).encode()
    assert _statement(client, "bank.csv", data).status_code == 201


def _checked_case(env) -> str:
    """A case of its own buyer whose checks found the invoice quantity to differ."""
    client, ws_id, db, _ = env
    with db.begin() as s:
        user = s.execute(select(AppUser)).scalars().first()
        case_id = seed_reviewed_case(s, s.get(Workspace, ws_id), user).case_id
    assert client.post(f"/v1/cases/{case_id}/checks").status_code == 200
    return case_id


def test_an_empty_workspace_has_nothing_waiting_and_no_figures(env) -> None:
    client = env[0]
    inbox = _inbox(client)
    assert [k for k, v in inbox.items() if v] == ["today"]
    body = _patterns(client)
    assert (body["customers"], body["prices"], body["repeats"]) == ([], [], [])
    assert body["margins"] == {"orders": [], "leftOut": []}
    assert body["cash"]["outstanding"] == "0.00"


def test_the_inbox_gathers_what_each_module_says_needs_attention(env) -> None:
    client, _, db, buyer = env
    late = _add(client, buyer, "LATE", _day(-3)).json()["salesOrderId"]
    _add(client, buyer, "FINE", _day(9))
    checked = _checked_case(env)
    approval, unknown = _case(env, "A-1"), _case(env, "A-2")
    closed = _checked_case(env)
    with db.begin() as s:
        s.get(Case, approval).state = "awaiting-approval"
        s.get(Case, closed).state = "closed"
        case = s.get(Case, unknown)
        case.state = "awaiting-approval"
        case.send_marker, case.send_marker_approval_id = "unknown", "x"
        case.send_marker_set_at = case.created_at
    _receive(
        client,
        f"{_day(-2)},NEFT somebody,,400.00",
        f"{_day(-2)},NEFT other,,50.50",
        f"{_day(-1)},Rent,90.00,",
    )
    _buy(client, "5", _day(-9), "PO-LATE")
    _buy(client, "50", _day(-9), "PO-FINE")
    licence = _required_id(client, "Licence")
    _copy(client, _required_id(client, "Lasting"), noExpiry="true")

    inbox = _inbox(client)
    [order] = inbox["orders"]
    assert (order["salesOrderId"], order["reasons"][0]["kind"]) == (late, "dispatch-overdue")
    assert {c["caseId"]: (len(c["issues"]), c["waiting"]) for c in inbox["cases"]} == {
        checked: (1, None),
        approval: (0, "approval"),
        unknown: (0, "send-result"),
    }
    [receipts] = inbox["receipts"]
    assert (receipts["fileName"], receipts["count"], receipts["amount"]) == ("bank.csv", 2, "450.50")  # fmt: skip
    [purchase] = inbox["purchases"]
    assert (purchase["reference"], purchase["vendorName"], purchase["daysLate"]) == ("PO-LATE", "Alpha", 4)  # fmt: skip
    [record] = inbox["records"]
    assert (record["requiredId"], record["status"]) == (licence, "missing")


def test_what_a_person_decided_no_longer_waits(env) -> None:
    client, _, _, _ = env
    case_id = _checked_case(env)
    [issue] = client.get(f"/v1/cases/{case_id}/exceptions").json()["items"]
    client.put(
        f"/v1/exceptions/{issue['exceptionId']}/resolution", json={"outcome": "not-an-issue"}
    )
    _receive(client, f"{_day(-2)},NEFT somebody,,400.00")
    [statement] = _inbox(client)["receipts"]
    rows = client.get(f"/v1/payments/statements/{statement['statementId']}").json()["transactions"]
    client.put(f"/v1/payments/transactions/{rows[0]['transactionId']}/match", json={"caseId": None})
    inbox = _inbox(client)
    assert (inbox["cases"], inbox["receipts"]) == ([], [])


def test_customers_show_their_share_and_time_to_pay_with_every_invoice(env) -> None:
    client, _, db, _ = env
    paid = [_case(env, f"PAID-{n}", "100.00", days=-60) for n in range(5)]
    _receive(client, *[f"{_day(-60 + 10 * (n + 1))},NEFT PAID-{n},,100.00" for n in range(5)])
    due = _case(env, "DUE-1", "500.00", days=-95)
    unread = _case(env, "NEW-1")
    guess = _case(env, "GUESS-1")
    with db.begin() as s:  # AI read a total and nobody confirmed it: not money owed
        ws_id = s.get(Case, guess).workspace_id
    _set(db, ws_id, guess, "unconfirmed", invoice__invoiceTotal="9000.00")

    body = _patterns(client)
    [zenith] = body["customers"]
    assert (zenith["invoiced"], zenith["invoicedShare"]) == ("1000.00", "100")
    assert (zenith["outstanding"], zenith["unknownTotals"]) == ("500.00", 2)
    assert (zenith["paidCount"], zenith["typicalDaysToPay"]) == (5, "30")
    by_case = {i["caseId"]: i for i in zenith["invoices"]}
    assert [by_case[c]["daysToPay"] for c in paid] == [10, 20, 30, 40, 50]
    assert (by_case[due]["daysToPay"], by_case[unread]["total"]) == (None, None)
    assert body["cash"]["outstandingByAge"]["90+"] == "500.00"
    assert body["cash"] == client.get("/v1/payments/receivables").json()["summary"]


def test_a_period_keeps_only_what_happened_in_it(env) -> None:
    client, _, _, buyer = env
    _case(env, "NEW", "100.00", days=0)
    _case(env, "OLD", "900.00", days=-800)
    _case(env, "UNDATED")
    _order_rod(client, "Alpha", "60", -800)
    _order_rod(client, "Beta", "66", -790)
    for n in range(2):
        added = _add(client, buyer, f"LATE-{n}", _day(-600 - n), orderedOn=_day(-700))
        assert added.status_code == 201, added.text

    def of(period: str) -> dict:
        answer = client.get(f"/v1/insights/patterns?period={period}")
        assert answer.status_code == 200, answer.text
        return answer.json()

    whole, month = of("all"), of("this-month")
    assert whole == _patterns(client)
    assert whole["period"] == {"name": "all", "first": None, "last": None}
    assert (len(whole["customers"][0]["invoices"]), whole["undated"]) == (3, 0)
    assert month["period"]["last"] == month["today"]
    assert [i["invoiceNumber"] for i in month["customers"][0]["invoices"]] == ["NEW"]
    assert (month["customers"][0]["invoiced"], month["undated"]) == ("100.00", 1)
    assert (len(whole["prices"]), month["prices"]) == (1, [])
    assert [r["kind"] for r in whole["repeats"]] == ["sent-late"]
    assert (month["repeats"], month["margins"]["leftOut"]) == ([], [])
    assert month["cash"] == whole["cash"]  # what is owed is always as of today
    assert client.get("/v1/insights/patterns?period=ever").status_code == 422


def test_months_show_invoiced_received_and_lateness(env) -> None:
    client, _, _, buyer = env
    case_id = _case(env, "INV-1", "100.00", days=0)
    _case(env, "UNDATED")
    _receive(client, f"{_day(0)},NEFT INV-1,,40.00", f"{_day(0)},NEFT nobody,,7.00")
    _add(client, buyer, "LATE", _day(-1))
    body = client.get("/v1/insights/trends").json()
    assert (len(body["months"]), body["undatedInvoices"]) == (12, 1)
    now = body["months"][-1]
    assert now["month"] == body["today"][:7]
    # Only money linked to a case counts, as in the case's own balance.
    assert (now["invoiced"], now["invoices"], now["received"]) == ("100.00", 1, "40.00")
    assert client.get(f"/v1/cases/{case_id}/payments").json()["received"] == "40.00"
    assert sum(m["dispatchLate"] for m in body["months"]) == 1


def _order_rod(client, vendor: str, rate: str, day: int, unit: str = "kg") -> None:
    csv = f"item,unit,qty,rate\nrod,{unit},50,{rate}\n"
    purchase = _purchase(client, f"Rod from {vendor}")
    quote = _quote(client, purchase, vendor, csv, reference=f"Q-{vendor}").json()
    placed = _place(client, quote["quotations"][0]["quotationId"], csv, f"PO-{vendor}", _day(day))
    assert placed.status_code == 201, placed.text


def test_a_price_move_compares_the_last_two_orders_in_the_same_unit(env) -> None:
    client = env[0]
    _order_rod(client, "Alpha", "60", -20)
    assert _patterns(client)["prices"] == []
    _order_rod(client, "Pieces", "900", -15, unit="nos")
    _order_rod(client, "Beta", "66", -10)
    [move] = _patterns(client)["prices"]
    assert (move["item"], move["changePercent"], move["extraCost"]) == ("rod", "10", "300.00")
    assert (move["before"]["reference"], move["last"]["reference"]) == ("PO-Alpha", "PO-Beta")
    assert (move["before"]["unitPrice"], move["last"]["vendorName"]) == ("60.00", "Beta")


def test_material_cost_is_set_against_the_invoice_or_the_order_says_why_not(env) -> None:
    client, _, _, buyer = env
    _order_rod(client, "Alpha", "60", -20)
    needs = "item,unit,needed,available\nROD,kg,10,10\n"

    def order(reference: str, *, sent: bool, csv: str = needs) -> str:
        order_id = _add(client, buyer, reference, _day(20)).json()["salesOrderId"]
        assert _materials(client, order_id, csv).status_code == 201
        if sent:
            _dispatch(client, order_id, _day(-2), GEAR_1="40", GEAR_2="10")
        return order_id

    done = order("SO-1", sent=True)
    order("SO-2", sent=False)
    order("SO-3", sent=True)  # its invoice has no confirmed taxable value
    order("SO-4", sent=True, csv="item,unit,needed,available\nPAINT,ltr,1,1\n")
    _case(env, "I-1", "1180.00", po="so-1", invoice__taxableTotal="1000.00")
    _case(env, "I-2", "590.00", po="SO-1", invoice__taxableTotal="500.00")
    _case(env, "I-3", po="SO-3")
    margins = _patterns(client)["margins"]
    assert margins["orders"] == [
        {
            "salesOrderId": done, "reference": "SO-1", "buyerName": "Zenith",
            "invoiced": "1500.00", "material": "600.00", "left": "900.00", "materialShare": "40",
        }
    ]  # fmt: skip
    assert [(o["reason"], [r["reference"] for r in o["orders"]]) for o in margins["leftOut"]] == [
        ("not-sent", ["SO-2"]),
        ("no-price", ["SO-4"]),
        ("no-invoice-value", ["SO-3"]),
    ]


def test_repeats_name_their_records_and_leave_out_false_alarms(env) -> None:
    client, _, db, buyer = env
    checked = [_checked_case(env) for _ in range(3)]
    with db.begin() as s:  # one buyer for all three, as when one customer keeps doing it
        first = s.get(Case, checked[0]).buyer_id
        for case_id in checked[1:]:
            s.get(Case, case_id).buyer_id = first
        last = s.execute(
            select(CaseException).where(CaseException.case_id == checked[2])
        ).scalar_one()
        exception_id = last.exception_id
    client.put(f"/v1/exceptions/{exception_id}/resolution", json={"outcome": "not-an-issue"})
    _upload(client, checked[0], "delivery-evidence", "Challan")
    for n, due in enumerate((-9, -8)):
        order_id = _add(client, buyer, f"S-{n}", _day(due)).json()["salesOrderId"]
        step = {"kind": "production-done", "dueOn": _day(-12), "doneOn": _day(-11 - n)}
        plan = {"dueOn": _day(due), "milestones": [step]}
        assert client.put(f"/v1/orders/{order_id}/plan", json=plan).status_code == 200
        _dispatch(client, order_id, _day(-2), GEAR_1="40", GEAR_2="10")
    _buy(client, "5", _day(-9), "P-1")
    _buy(client, "5", _day(-9), "P-2")
    _buy(client, "50", _day(-9), "P-3")

    repeats = {(r["kind"], r["subject"]): r for r in _patterns(client)["repeats"]}
    quantity = repeats["exception", "quantity-mismatch"]
    assert (quantity["count"], quantity["outOf"]) == (2, 3)
    assert {r["id"] for r in quantity["records"]} == set(checked[:2])
    assert repeats["missing-document", "delivery-evidence"]["count"] == 2
    assert repeats["missing-document", "buyer-receipt"]["count"] == 3
    supplier = repeats["supplier-late", "delivery"]
    assert (supplier["who"], supplier["count"], supplier["outOf"]) == ("Alpha", 2, 2)
    assert {r["type"] for r in supplier["records"]} == {"purchase"}
    sent = repeats["sent-late", "dispatch"]
    assert [r["label"] for r in sent["records"]] == ["S-0", "S-1"]
    assert ("step-late", "production-done") not in repeats  # late once is not a pattern


def test_another_workspace_sees_none_of_it_and_queries_do_not_grow(
    env, settings, migrated_db, tmp_path
) -> None:
    client, _, db, buyer = env

    def queries(path: str) -> int:
        seen: list[str] = []
        listener = lambda *args: seen.append(args[2])  # noqa: E731
        event.listen(db.engine, "before_cursor_execute", listener)
        try:
            assert client.get(path).status_code == 200
        finally:
            event.remove(db.engine, "before_cursor_execute", listener)
        return len(seen)

    def add(n: int) -> None:
        _case(env, f"I-{n}", "100.00")
        _add(client, buyer, f"O-{n}", _day(-1))
        _buy(client, "5", _day(-9), f"P-{n}")
        _required_id(client, f"R-{n}")
        _checked_case(env)

    add(0)
    paths = ("/v1/insights/inbox", "/v1/insights/patterns", "/v1/insights/trends")
    few = [queries(p) for p in paths]
    for n in range(1, 4):
        add(n)
    assert [queries(p) for p in paths] == few
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    assert [k for k, v in _inbox(other).items() if v] == ["today"]
    assert _patterns(other)["customers"] == []
