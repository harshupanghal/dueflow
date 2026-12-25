"""Which sources are shown for a question, and when none is."""

from __future__ import annotations

import pytest

from app.knowledge.ranking import MAX_RESULTS, Source, best, enough, nowhere


def source(name: str, text: str, title: str = "", group: str | None = None) -> Source:
    return Source(name, group or name, set(text.split()), set(title.split()))


@pytest.mark.parametrize(
    ("found", "asked", "expected"),
    [(1, 1, True), (1, 2, False), (2, 2, True), (1, 3, False), (2, 3, True), (2, 4, False)],
)
def test_more_than_half_of_the_words_are_needed(found: int, asked: int, expected: bool) -> None:
    assert enough(found, asked) is expected


def test_one_shared_word_is_not_an_answer() -> None:
    sources = [source("a", "gear steel"), source("b", "steel hardness reject")]
    assert best(sources, {"hardness", "reject", "gear"}) == ["b"]
    assert best(sources, {"leave", "policy", "steel"}) == []
    assert best([], {"gear"}) == []


def test_order_is_most_words_then_text_before_title_then_the_rarer_word() -> None:
    sources = [
        source("title", "steps", "gear inspect"),
        source("two", "gear inspect"),
        source("three", "gear inspect bore"),
    ]
    assert best(sources, {"gear", "inspect", "bore"}) == ["three", "two", "title"]
    about = [source("aside", "gear"), source("about", "gear", "gear")]
    assert best(about, {"gear"}) == ["about", "aside"]
    rare = [source("common", "a b x"), source("rare", "a c x"), source("other", "a b")]
    assert best(rare, {"a", "b", "c"}) == ["rare", "common", "other"]


def test_one_document_cannot_fill_the_answer() -> None:
    long_document = [source(f"p{n}", "gear", group="d") for n in range(6)]
    others = [source(f"d{n}", "gear") for n in range(12)]
    shown = best([*long_document, *others], {"gear"})
    assert shown[:4] == ["p0", "p1", "p2", "d0"]
    assert len(shown) == MAX_RESULTS


def test_words_no_source_holds_are_named() -> None:
    sources = [source("a", "gear"), source("b", "", "steel")]
    assert nowhere(sources, {"gear", "steel", "forklift"}) == {"forklift"}
