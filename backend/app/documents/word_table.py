"""A table rebuilt from where each word stands on a page: fixed code, no AI, no I/O.

Words on one height are a line; words close together are one cell; a cell belongs to the title it
stands under. What stands under no title goes to the nearest one, so a caller must show the person
the text of the line beside whatever was read from it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from app.documents.csv_table import columns_of

GAP = 0.9  # of a word's height: a wider gap starts a new cell
LONGEST_TITLE = 200  # characters looked at; a pattern on a page-long "title" would take minutes
_ASIDE = re.compile(r"\(.*?\)|\bin (?:rs|inr)\b\.?|₹", re.IGNORECASE)


@dataclass(frozen=True)
class Word:
    text: str
    left: float
    top: float
    width: float
    height: float
    sure: bool = True  # False when a scan was hard to read here

    @property
    def right(self) -> float:
        return self.left + self.width


Cell = tuple[Word, ...]  # from left to right
Line = tuple[Cell, ...]


@dataclass(frozen=True)
class Column:
    name: str | None  # None when the title is not one the caller knows
    left: float
    right: float

    def distance(self, left: float, right: float) -> float:
        """Zero when they share any width."""
        return max(self.left - right, left - self.right, 0)


def cell_text(cell: Sequence[Word]) -> str:
    return " ".join(word.text for word in cell)


def line_text(line: Line) -> str:
    return "  ".join(cell_text(cell) for cell in line)


def _overlap(one: Sequence[Word], other: Sequence[Word]) -> bool:
    return one[0].left <= other[-1].right and other[0].left <= one[-1].right


def _middle(word: Word) -> float:
    return word.top + word.height / 2


def _cells(words: list[Word]) -> Line:
    words = sorted(words, key=lambda w: w.left)
    cells = [[words[0]]]
    for before, word in pairwise(words):
        if word.left - before.right > GAP * min(before.height, word.height):
            cells.append([])
        cells[-1].append(word)
    return tuple(tuple(cell) for cell in cells)


def lines_of(words: Sequence[Word]) -> list[Line]:
    """The lines of one page from top to bottom."""
    groups: list[list[Word]] = []
    for word in sorted(words, key=_middle):
        if groups and _middle(word) - _middle(groups[-1][0]) <= groups[-1][0].height / 2:
            groups[-1].append(word)
        else:
            groups.append([word])
    return [_cells(group) for group in groups]


def _named(cell: Cell, known: Mapping[str, tuple[str, ...]]) -> list[Column]:
    """One column for a title; several when each of its words is a title of its own."""
    [name] = columns_of([_ASIDE.sub("", cell_text(cell)[:LONGEST_TITLE])], known)
    if name is None and len(cell) > 1:
        apart = columns_of([word.text for word in cell], known)
        if all(apart):
            return [Column(n, w.left, w.right) for n, w in zip(apart, cell, strict=True)]
    return [Column(name, cell[0].left, cell[-1].right)]


def columns_in(line: Line, known: Mapping[str, tuple[str, ...]]) -> list[Column]:
    return [column for cell in line for column in _named(cell, known)]


def _joined(words: Sequence[Word]) -> Word:
    left = min(w.left for w in words)
    right = max(w.right for w in words)
    return Word(cell_text(words), left, words[0].top, right - left, words[0].height)


def stacked(upper: Line, lower: Line) -> Line:
    """Two lines of titles as one: ``Unit`` above ``price`` is ``Unit price``."""
    cells = [list(cell) for cell in upper]
    for cell in lower:
        over = [c for c in cells if _overlap(c, cell)]
        if len(over) == 1:
            over[0].extend(cell)
        else:
            cells.append(list(cell))
    return tuple((_joined(c),) for c in cells)


def under(line: Line, columns: Sequence[Column]) -> dict[str | None, list[Word]]:
    """The words of a line by the title they stand under, in reading order."""
    placed: dict[str | None, list[Word]] = {}
    for cell in line:
        above = [c for c in columns if c.distance(cell[0].left, cell[-1].right) == 0]
        for word in cell:
            column = (
                above[0]
                if len(above) == 1
                else min(columns, key=lambda c: c.distance(word.left, word.right))
            )
            placed.setdefault(column.name, []).append(word)
    return placed
