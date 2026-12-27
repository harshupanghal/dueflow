"""Which question of the closed set was asked (pure).

Every word has to be accounted for: by the kind of question, a name from the records, a period or a
number of days. One word nobody expected and there is no answer, because a question half understood
is a wrong answer.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.ask.kinds import FILLER, KINDS, VOCABULARY, Kind
from app.knowledge.words import terms, words

Names = Mapping[str, Mapping[str, str]]  # by type: id and name
# A person writes "Zenith" for "Zenith Motors Pvt Ltd", but an item or order number in full.
_SHORTENED = {"buyer"}


@dataclass(frozen=True)
class Asked:
    kind: Kind
    named: str | None = None  # id of the record it is about
    period: str | None = None
    over_days: int | None = None


@dataclass(frozen=True)
class NotUnderstood:
    words: list[str] = field(default_factory=list)  # as typed
    which: list[str] = field(default_factory=list)  # names that all fit
    kinds: list[Kind] = field(default_factory=list)  # questions it could have been


def _term(word: str) -> str:
    return next(iter(terms(word)))


def _sequence(text: str) -> tuple[str, ...]:
    return tuple(w.term for w in words(text))


_PERIODS = {
    _sequence(phrase): name
    for phrase, name in {
        "this month": "this-month",
        "last month": "last-month",
        "last 3 months": "last-3-months",
        "last three months": "last-3-months",
        "this year": "this-year",
        "this financial year": "this-year",
        "last year": "last-year",
        "last financial year": "last-year",
    }.items()
}
_OVER = [_sequence(p) for p in ("over", "more than", "older than", "longer than")]


def _find(sequence: Sequence[str], text: Sequence[str]) -> int | None:
    size = len(sequence)
    starts = (i for i in range(len(text) - size + 1) if tuple(text[i : i + size]) == sequence)
    return next(starts, None)


def _period(text: list[str]) -> tuple[str | None, set[int]]:
    for phrase, name in _PERIODS.items():
        if (at := _find(phrase, text)) is not None:
            return name, set(range(at, at + len(phrase)))
    return None, set()


def _days(text: list[str]) -> tuple[int | None, set[int]]:
    """ "over 90 days" and its like; any other number stays a word nobody expected."""
    for at in range(1, len(text) - 1):
        number = text[at]
        if not (number.isascii() and number.isdigit() and len(number) <= 4):
            continue
        for over in _OVER:
            start = at - len(over)
            if start >= 0 and tuple(text[start:at]) == over and text[at + 1] == _term("days"):
                return int(number), set(range(start, at + 2))
    return None, set()


def _mentions(kind: str, names: Mapping[str, str], text: list[str]) -> dict[str, set[int]]:
    """The records the longest matching name stands for, with the words that name them."""
    found: dict[str, tuple[int, bool, set[int]]] = {}
    for record_id, name in names.items():
        full = _sequence(name)
        for start in range(len(text)):
            size = 0
            while (
                size < len(full) and start + size < len(text) and text[start + size] == full[size]
            ):
                size += 1
            whole = size == len(full)
            if size == 0 or not (whole or kind in _SHORTENED):
                continue
            # "stock" does not mean the buyer "Stock Traders", but "stock traders" does.
            if set(full[:size]) <= VOCABULARY and not (whole and size > 1):
                continue
            if record_id not in found or size > found[record_id][0]:
                found[record_id] = (size, whole, set(range(start, start + size)))
    best = max((f[:2] for f in found.values()), default=None)
    return {i: at for i, (size, whole, at) in found.items() if (size, whole) == best}


def _fits(kind: Kind, text: list[str], used: set[int]) -> list[int] | None:
    """The words left over for this kind of question, or ``None`` when it was not asked."""
    if any(_find(_sequence(" ".join(p)), text) is not None for p in kind.never):
        return None
    free = [i for i in range(len(text)) if i not in used]
    if not all(any(text[i] in group for i in free) for group in kind.needs):
        return None
    allowed = FILLER | kind.may.union(*kind.needs)
    return [i for i in free if text[i] not in allowed]


def understand(question: str, names: Names) -> Asked | NotUnderstood:
    found = list(words(question))
    text = [w.term for w in found]
    typed = [question[w.start : w.end] for w in found]
    period, period_words = _period(text)
    over_days, day_words = _days(text)
    fitting: list[Asked] = []
    several: list[str] = []
    missed: list[tuple[int, list[int]]] = []
    close: list[Kind] = []
    known = period_words | day_words
    for kind in KINDS:
        mentioned = _mentions(kind.names, names.get(kind.names, {}), text) if kind.names else {}
        used = set().union(*mentioned.values()) if mentioned else set()
        known |= used
        used |= period_words if kind.period else set()
        used |= day_words if kind.days else set()
        left = _fits(kind, text, used)
        if left is None or (kind.must_name and not mentioned) or (kind.period and not period):
            continue
        if left:
            missed.append((len(left), left))
            close.append(kind)
        elif len(mentioned) > 1:
            several = sorted(names[kind.names or ""][i] for i in mentioned)
        else:
            named = next(iter(mentioned), None)
            days = over_days if kind.days else None
            fitting.append(Asked(kind, named, period if kind.period else None, days))
    if several:
        return NotUnderstood(which=several)
    # Naming the record, then more groups of words, says more exactly what was asked.
    fitting.sort(key=lambda a: (a.kind.must_name, len(a.kind.needs)), reverse=True)
    if len(fitting) > 1 and _rank(fitting[0]) == _rank(fitting[1]):
        return NotUnderstood(kinds=[a.kind for a in fitting])
    if fitting:
        return fitting[0]
    if missed:
        unknown = min(missed)[1]
    else:
        unknown = [i for i, t in enumerate(text) if t not in VOCABULARY and i not in known]
    return NotUnderstood(words=[typed[i] for i in unknown], kinds=close)


def _rank(asked: Asked) -> tuple[bool, int]:
    return asked.kind.must_name, len(asked.kind.needs)
