"""The closed set of questions DueFlow can answer, and the words each is recognised by."""

from __future__ import annotations

from dataclasses import dataclass

from app.knowledge.words import terms

Terms = frozenset[str]


def _t(text: str) -> Terms:
    return frozenset(terms(text))


# Words that change nothing about what is asked. "Not", "no", "without", "and", "or" are left out on
# purpose: a question with one of them is only answered when the kind of question expects it.
FILLER = _t(
    "a about an any are as at be can could did do does for from give had has have how i in is it its "
    "list many me much my now of on our please right see show so still tell that the their them "
    "there these they this those to today us was we were what when where which who will with would "
    "you your currently all"
)


@dataclass(frozen=True)
class Kind:
    name: str
    example: str  # {buyer}, {item} and {order} stand for a name from the records
    needs: tuple[Terms, ...]  # one word of every group must be there
    may: Terms = frozenset()  # other words that fit the question
    names: str | None = None  # buyer | item | order: what it can be about
    must_name: bool = False
    period: bool = False  # needs a period such as "last month"
    days: bool = False  # may say "over 90 days"
    never: tuple[tuple[str, ...], ...] = ()  # words in this order ask something else


_LATE = _t("late overdue delayed behind")
_ORDER = _t("order dispatch shipment delivery")
_CUSTOMER = _t("customer buyer client")

KINDS = (
    Kind(
        "owed",
        "Who owes us the most?",
        (_t("owe owes owed owing outstanding unpaid receivables"),),
        _t("money amount invoice total most payment") | _CUSTOMER,
        days=True,
        never=(("we", "owe"), ("i", "owe")),
    ),
    Kind(
        "owed-by",
        "How much does {buyer} owe us?",
        (_t("owe owes owed owing outstanding unpaid receivables"),),
        _t("money amount invoice total payment") | _CUSTOMER,
        names="buyer",
        must_name=True,
        days=True,
        never=(("we", "owe"), ("i", "owe")),
    ),
    Kind(
        "time-to-pay",
        "How long does {buyer} take to pay?",
        (_t("pay pays paying payment"), _t("long days usual usually typical slow slowest")),
        _t("take takes time invoice") | _CUSTOMER,
        names="buyer",
    ),
    Kind(
        "orders-late",
        "Which orders are late?",
        (_LATE, _ORDER),
        _CUSTOMER,
        names="buyer",
    ),
    Kind(
        "orders-attention",
        "Which orders need attention?",
        (_t("attention"), _ORDER),
        _t("need") | _CUSTOMER,
        names="buyer",
    ),
    Kind(
        "material-short",
        "Which orders are short of material?",
        (_t("short shortage missing lacking"), _t("material stock")),
        _t("order need waiting") | _CUSTOMER,
        names="buyer",
    ),
    Kind(
        "order",
        "Where does order {order} stand?",
        (),
        _t("order status stand late ready due dispatched delivered delivery progress happening"),
        names="order",
        must_name=True,
    ),
    Kind(
        "suppliers-late",
        "Which suppliers are late?",
        (_LATE, _t("supplier vendor purchase delivery")),
        _t("order"),
    ),
    Kind(
        "approvals",
        "What is waiting for approval?",
        (_t("approval approve"),),
        _t("wait waiting message draft case need pending"),
    ),
    Kind(
        "cases-open",
        "Which cases have open differences?",
        (_t("exception difference mismatch problem issue"),),
        _t("case invoice open unresolved") | _CUSTOMER,
        names="buyer",
    ),
    Kind(
        "records-due",
        "Which licences or certificates have expired?",
        (
            _t("licence license certificate record"),
            _t("expire expired expiring expiry missing end ending renew renewal"),
        ),
        _t("or soon need due"),
    ),
    Kind(
        "stock",
        "How much {item} do we have?",
        (_t("stock inventory have left available"),),
        _t("quantity"),
        names="item",
        must_name=True,
    ),
    Kind(
        "price",
        "What did we last pay for {item}?",
        (_t("price pay paid cost rate"),),
        _t("last latest order bought buy purchase supplier"),
        names="item",
        must_name=True,
    ),
    Kind(
        "receipts-open",
        "Which receipts have no invoice?",
        (_t("receipt payment money credit"), _t("no without unmatched unlinked")),
        _t("invoice case bank matched received"),
    ),
    Kind(
        "invoiced",
        "How much did we invoice last month?",
        (_t("invoice invoiced billed bill"),),
        _t("total amount money"),
        period=True,
    ),
    Kind(
        "received",
        "How much did we receive this month?",
        (_t("receive received collect collected"),),
        _t("total amount money payment bank"),
        period=True,
    ),
)

VOCABULARY = FILLER.union(*(k.may.union(*k.needs) for k in KINDS))
