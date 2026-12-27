"""Questions through the API: figures agree with the screens, and nothing crosses a workspace."""

from __future__ import annotations

from app.platform.models import Case
from tests.u1.apihelp import signed_in
from tests.u1.compliance.test_compliance_api import _copy, _required_id
from tests.u1.fulfilment.test_orders_api import _add, _day, _dispatch, _materials
from tests.u1.fulfilment.test_orders_api import _purchase_order as _buy
from tests.u1.insights.test_insights_api import (  # noqa: F401 - env is a fixture
    _case,
    _checked_case,
    _order_rod,
    _receive,
    env,
)


def _reply(client, question: str) -> dict:
    answer = client.post("/v1/ask", json={"question": question})
    assert answer.status_code == 200, answer.text
    return answer.json()


def _ask(client, question: str) -> dict:
    reply = _reply(client, question)
    assert reply["answer"], reply
    return reply["answer"]


def test_an_empty_workspace_gets_plain_answers_not_errors(env) -> None:  # noqa: F811
    client = env[0]
    examples = client.get("/v1/ask/examples").json()["examples"]
    assert "How much does Zenith owe us?" in examples
    assert not any("{" in e or "order {" in e for e in examples)
    for question in examples:
        answer = _ask(client, question)
        assert (answer["rows"], answer["total"]) == ([], 0), question


def test_what_is_owed_agrees_with_receivables(env) -> None:  # noqa: F811
    client, ws_id, db, buyer = env
    old = _case(env, "OLD", "500.00", days=-95)
    new = _case(env, "NEW", "120000.00", days=-3)
    _case(env, "UNREAD")
    _receive(client, f"{_day(-1)},NEFT NEW,,20000.00", f"{_day(-1)},NEFT nobody,,7.00")
    assert client.get("/v1/payments/receivables").json()["summary"]["outstanding"] == "100500.00"

    whole = _ask(client, "Who owes us the most?")
    assert whole["sentence"] == "Your customers owe 1,00,500.00. Zenith owes the most."
    assert [(r["label"], r["value"], r["note"]) for r in whole["rows"]] == [
        ("Zenith", "100500.00", "2 invoices")
    ]
    assert whole["notes"] == ["1 case without a confirmed invoice total not counted."]
    zenith = _ask(client, "How much does Zenith owe?")
    assert [r["id"] for r in zenith["rows"]] == [old, new]
    late = _ask(client, "Invoices unpaid over 90 days")
    assert ([r["id"] for r in late["rows"]], late["total"]) == ([old], 1)
    assert "knows no due date" in late["notes"][1]
    assert "nothing" in _ask(client, "invoices unpaid over 900 days")["sentence"]

    receipts = _ask(client, "Which receipts have no invoice?")
    assert receipts["sentence"] == "1 receipt without an invoice, 7.00 in all."
    month = _ask(client, "How much did we receive this year?")
    assert month["sentence"].startswith("The bank received ")
    invoiced = _ask(client, "how much did we invoice this year")
    assert invoiced["notes"][0] == "Confirmed invoice totals only."


def test_time_to_pay_needs_history(env) -> None:  # noqa: F811
    client = env[0]
    for n in range(5):
        _case(env, f"PAID-{n}", "100.00", days=-60)
        if n == 3:
            _receive(client, *[f"{_day(-40)},NEFT PAID-{i},,100.00" for i in range(4)])
            early = _ask(client, "How long does Zenith take to pay?")
            assert "too little history to say for Zenith: 4 paid invoices" in early["sentence"]
    _receive(client, f"{_day(-40)},NEFT PAID-4,,100.00")
    assert _ask(client, "How long does Zenith take to pay?")["sentence"] == (
        "Zenith usually pays after 20 days."
    )


def test_orders_and_suppliers(env) -> None:  # noqa: F811
    client, _, _, buyer = env
    late = _add(client, buyer, "SO-LATE", _day(-3)).json()["salesOrderId"]
    _add(client, buyer, "SO-OPEN")
    fine = _add(client, buyer, "SO-FINE", _day(9)).json()["salesOrderId"]
    _dispatch(client, fine, _day(-2), GEAR_1="40", GEAR_2="10")
    _materials(client, late, "item,unit,needed,available\nROD,kg,10,4\n")
    _buy(client, "5", _day(-9), "PO-LATE")

    orders = _ask(client, "Which orders are late?")
    assert [r["id"] for r in orders["rows"]] == [late]
    assert orders["rows"][0]["reasons"][0]["kind"] == "dispatch-overdue"
    assert orders["notes"] == ["1 order without a promised date: nobody can say."]
    assert _ask(client, "which orders need attention")["total"] == 1
    short = _ask(client, "Which orders are short of material?")
    assert short["rows"][0]["reasons"] == [
        {"kind": "material-short", "subject": "ROD", "days": None, "quantity": "6"}
    ]
    assert short["notes"] == ["1 order without a material list: not known."]
    one = _ask(client, "Where does order SO-LATE stand?")
    assert one["sentence"].startswith(f"Order SO-LATE for Zenith is promised for {_day(-3)}, 0 of")
    assert one["page"] == f"/orders/{late}"
    suppliers = _ask(client, "Which suppliers are late?")
    assert suppliers["sentence"] == "1 supplier delivery overdue, from 1 supplier."
    assert (suppliers["rows"][0]["who"], suppliers["rows"][0]["value"]) == ("Alpha", "4")


def test_cases_records_stock_and_prices(env) -> None:  # noqa: F811
    client, _, db, _ = env
    checked = _checked_case(env)
    waiting = _case(env, "A-1")
    with db.begin() as s:
        s.get(Case, waiting).state = "awaiting-approval"
    assert [r["id"] for r in _ask(client, "Which cases have open differences?")["rows"]] == [
        checked
    ]
    assert [r["id"] for r in _ask(client, "What is waiting for approval?")["rows"]] == [waiting]
    licence = _required_id(client, "Licence")
    _copy(client, _required_id(client, "Lasting"), noExpiry="true")
    [record] = _ask(client, "Which licences have expired?")["rows"]
    assert (record["id"], record["standing"]["status"]) == (licence, "missing")

    _order_rod(client, "Alpha", "60", -20)
    assert (
        _ask(client, "how much rod do we have")["sentence"] == "No stock count has been added yet."
    )
    added = client.post(
        "/v1/signals/stock",
        data={"asOf": _day(0)},
        files={
            "file": ("s.csv", b"item,unit,qty,location\nROD,kg,30,A\nrod,kg,12.5,B\n", "text/csv")
        },
    )
    assert added.status_code == 201, added.text
    stock = _ask(client, "how much rod do we have")
    assert stock["sentence"].startswith("42.5 kg of ROD in the stock count of ")
    assert [(r["who"], r["value"]) for r in stock["rows"]] == [("A", "30"), ("B", "12.5")]
    price = _ask(client, "What did we last pay for rod?")
    assert "was at 60.00 per kg" in price["sentence"]
    assert price["rows"][0]["who"] == "Alpha"


def test_no_answer_names_the_words_and_offers_the_closest_question_first(env) -> None:  # noqa: F811
    client = env[0]
    reply = _reply(client, "Which orders are not late?")
    assert reply["answer"] is None
    assert reply["notUnderstood"] == {"words": ["not"], "which": []}
    assert reply["examples"][0] == "Which orders are late?"
    assert client.post("/v1/ask", json={"question": ""}).status_code == 422
    assert client.post("/v1/ask", json={"question": "x" * 201}).status_code == 422


def test_another_workspace_is_never_named_or_counted(env, settings, migrated_db, tmp_path) -> None:  # noqa: F811
    _case(env, "OLD", "500.00", days=-95)
    other, _, _ = signed_in(settings, migrated_db, tmp_path, "o@other.example.test", name="Other")
    assert _reply(other, "How much does Zenith owe?")["notUnderstood"]["words"] == ["Zenith"]
    assert _ask(other, "Who owes us the most?")["rows"] == []
