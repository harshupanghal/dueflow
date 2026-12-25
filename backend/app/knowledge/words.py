"""Words of a text and of a question, and the passages a page is cut into (pure, no AI).

The same small rules run over both sides, so a word is found in its common English forms
("inspected", "inspection"). It knows no synonyms: what it cannot find is said, not guessed.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

PASSAGE_CHARACTERS = 600
_SHORT = 3  # words up to this length are left as they are

_FILLER = frozenset(
    "a about an and any are as at be by can did do does find for from had has have how i if in is it "
    "its me my not of on or our should show that the their there this to us was we were what when "
    "where which who why will with you your".split()
)


@dataclass(frozen=True)
class Word:
    start: int
    end: int
    term: str


@dataclass(frozen=True)
class Segment:
    text: str
    found: bool


def _stem(word: str) -> str:
    """A crude common root of an English word; anything else stays as it is."""
    if not (word.isascii() and word.isalpha()) or len(word) <= _SHORT:
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    for ending, least in (("ing", 3), ("ed", 3), ("ion", 5)):
        rest = word.removesuffix(ending)
        if rest != word and len(rest) >= least:
            twice = rest[-1] == rest[-2] and rest[-1] not in "lsz"
            word = rest[:-1] if twice else rest
            break
    return word.removesuffix("e") if len(word) > _SHORT else word


def _is_word_character(character: str) -> bool:
    return unicodedata.category(character)[0] in "LNM"  # marks too: Hindi vowels are marks


def words(text: str) -> Iterator[Word]:
    start = None
    for at, character in enumerate(text + " "):
        if _is_word_character(character):
            start = at if start is None else start
        elif start is not None:
            plain = unicodedata.normalize("NFKC", text[start:at]).casefold()
            yield Word(start, at, _stem(plain))
            start = None


def terms(text: str) -> set[str]:
    return {word.term for word in words(text)}


def question_terms(question: str) -> dict[str, str]:
    """Each term asked for with the word as it was typed; filler words ask for nothing."""
    found: dict[str, str] = {}
    for word in words(question):
        typed = question[word.start : word.end]
        if typed.casefold() not in _FILLER:
            found.setdefault(word.term, typed)
    return found


def segments(text: str, wanted: Iterable[str]) -> list[Segment]:
    """The whole text in order, cut where a wanted word starts and ends."""
    asked = set(wanted)
    parts: list[Segment] = []
    at = 0
    for word in words(text):
        if word.term in asked:
            parts += [
                Segment(text[at : word.start], found=False),
                Segment(text[word.start : word.end], found=True),
            ]
            at = word.end
    return [p for p in [*parts, Segment(text[at:], found=False)] if p.text]


def _pieces(line: str) -> Iterator[str]:
    """A line longer than a passage, cut at spaces where there are any."""
    while len(line) > PASSAGE_CHARACTERS:
        cut = line.rfind(" ", 1, PASSAGE_CHARACTERS) + 1 or PASSAGE_CHARACTERS
        yield line[:cut].rstrip()
        line = line[cut:]
    yield line


def passages(page: str) -> list[str]:
    """The page's own lines, in order, a readable amount at a time."""
    found: list[str] = []
    current = ""
    for line in page.replace("\x00", "").splitlines():
        text = line.strip()
        if not text:
            if len(current) >= PASSAGE_CHARACTERS // 2:  # a paragraph ends a passage worth reading
                found.append(current)
                current = ""
            continue
        for piece in _pieces(text):
            if current and len(current) + len(piece) + 1 > PASSAGE_CHARACTERS:
                found.append(current)
                current = ""
            current = f"{current}\n{piece}" if current else piece
    return [*found, current] if current else found
