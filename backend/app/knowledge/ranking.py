"""Which sources answer a question, by counted words only (pure).

A source counts only when it holds more than half of the words asked for; one shared word is not
an answer to three. Order: most words, most of them in the text itself, then in its title too,
rarest words, then the order the sources were given in.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

MAX_PER_DOCUMENT = 3
MAX_RESULTS = 10


@dataclass(frozen=True)
class Source:
    source_id: str
    group: str  # sources of one document or case share it
    text_terms: AbstractSet[str]
    title_terms: AbstractSet[str]


def enough(found: int, asked: int) -> bool:
    return found * 2 > asked


def best(sources: Sequence[Source], asked: AbstractSet[str]) -> list[str]:
    """Ids of the sources to show, best first."""
    matches = [(s, asked & (s.text_terms | s.title_terms)) for s in sources]
    seen_in = Counter(term for _, found in matches for term in found)
    good = [(s, found) for s, found in matches if enough(len(found), len(asked))]
    good.sort(
        key=lambda m: (
            -len(m[1]),
            -len(asked & m[0].text_terms),
            -len(asked & m[0].title_terms),
            sum(seen_in[term] for term in m[1]),
        )
    )
    shown: list[str] = []
    taken: Counter[str] = Counter()
    for source, _ in good:
        if taken[source.group] < MAX_PER_DOCUMENT and len(shown) < MAX_RESULTS:
            taken[source.group] += 1
            shown.append(source.source_id)
    return shown


def nowhere(sources: Sequence[Source], asked: AbstractSet[str]) -> set[str]:
    """Words no source holds at all, so the person knows what was not found."""
    held: set[str] = set()
    for source in sources:
        held |= source.text_terms | source.title_terms
    return set(asked) - held
