"""The words of texts and questions, and how a page becomes passages."""

from __future__ import annotations

import pytest

from app.knowledge.words import PASSAGE_CHARACTERS, passages, question_terms, segments, terms


@pytest.mark.parametrize(
    "forms",
    [
        ("inspect", "inspects", "Inspected", "INSPECTING", "inspection", "inspections"),
        ("policy", "policies"),
        ("approve", "approved", "approving"),
        ("machine", "machines"),
        ("ship", "shipped", "shipping"),
        ("process", "processes"),
        ("pass", "passed", "passing"),
        ("box", "boxes"),
        ("die", "dies"),
        ("fill", "filling"),
        ("ofﬁce", "office"),  # the joined letters some PDFs carry
    ],
)
def test_common_forms_of_a_word_are_one_term(forms: tuple[str, ...]) -> None:
    assert len(terms(" ".join(forms))) == 1


@pytest.mark.parametrize(("one", "other"), [("gas", "ga"), ("station", "state"), ("need", "ne")])
def test_short_words_are_not_cut_to_nothing(one: str, other: str) -> None:
    assert terms(one) != terms(other)


def test_codes_split_at_their_signs_and_hindi_words_stay_whole() -> None:
    assert terms("EN8-ROD/32") == {"en8", "rod", "32"}
    assert terms("निरीक्षण की विधि") == {"निरीक्षण", "की", "विधि"}
    assert terms(" -- ") == set()


def test_a_question_keeps_its_meaningful_words_as_typed() -> None:
    assert question_terms("Where is the Inspection procedure for inspected GEARS?") == {
        "inspect": "Inspection",
        "procedur": "procedure",
        "gear": "GEARS",
    }
    assert question_terms("what is this about?") == {}


def test_segments_give_the_whole_text_back_with_the_found_words_marked() -> None:
    text = "Gears are inspected (100%)."
    parts = segments(text, {"gear", "inspect"})
    assert "".join(p.text for p in parts) == text
    assert [p.text for p in parts if p.found] == ["Gears", "inspected"]
    assert [p.found for p in segments("none here", {"gear"})] == [False]
    assert segments("", {"gear"}) == []


def test_a_page_is_cut_at_lines_and_paragraphs_and_loses_no_word() -> None:
    line = "Check the bore with a plug gauge."
    short = f"{line}\n\n{line}"
    assert passages(short) == [f"{line}\n{line}"]  # two short paragraphs read as one
    paragraph = "\n".join([line] * 10)
    assert passages(f"{paragraph}\n\n{line}\n") == [paragraph, line]
    long_page = "\n".join(f"{line} {n}" for n in range(60))
    cut = passages(long_page)
    assert "\n".join(cut) == long_page
    assert len(cut) > 3 and all(len(p) <= PASSAGE_CHARACTERS for p in cut)
    assert passages(" \n\n") == []


def test_a_line_longer_than_a_passage_is_cut_at_spaces_when_it_has_any() -> None:
    line = " ".join(["torque"] * 200)
    cut = passages(line)
    assert " ".join(cut) == line
    assert all(len(p) <= PASSAGE_CHARACTERS for p in cut)
    assert [len(p) for p in passages("x" * 1300)] == [600, 600, 100]
    assert passages("a\x00b") == ["ab"]  # PostgreSQL keeps no zero character
