"""Finding priced lines by where the words stand: what is read, what is left blank and why."""

from __future__ import annotations

import pytest

from app.documents.word_table import Word, columns_in, lines_of
from app.procurement.page_lines import MAX_ROWS, TITLES, Found, find_lines

HEAD = (0, "Item", "Description", "Qty", "Unit", "Rate", "GST %", "Amount")
AT = (0, 80, 220, 300, 350, 430, 500)


def words(*rows: tuple[float | str, ...]) -> list[Word]:
    """Rows of (top, cell, cell …): 5 points a letter, words of a cell one letter apart."""
    out = []
    for top, *cells in rows:
        for x, cell in zip(AT, cells, strict=False):
            left = float(x)
            for text in str(cell).split():
                sure = not text.endswith("~")
                text = text.rstrip("~")
                out.append(Word(text, left, float(top), 5.0 * len(text), 10, sure))
                left += 5 * len(text) + 5
    return out


def read(*rows: tuple[float | str, ...]) -> Found:
    return find_lines([words(HEAD, *rows)])


def test_a_line_is_read_into_plain_digits() -> None:
    [line] = read((20, "MS-10", "MS rod", "1,18,250.50", "KG", "Rs. 61.2550", "18%", "")).lines
    assert (line.item, line.description, line.unit) == ("MS-10", "MS rod", "kg")
    assert (line.quantity, line.unit_price, line.tax_rate) == ("118250.5", "61.2550", "18")
    assert (line.page, line.check) == (1, None)
    assert line.text == "MS-10  MS rod  1,18,250.50  KG  Rs. 61.2550  18%"


def test_a_unit_written_with_the_quantity_is_the_unit() -> None:
    [line] = read((20, "BOLT", "", "100 Nos.", "", "4/kg", "", "400")).lines
    assert (line.quantity, line.unit, line.unit_price, line.check) == ("100", "nos", "4", None)


@pytest.mark.parametrize(
    ("quantity", "rate", "why"),
    [
        ("1,18", "62", "The quantity could not be read."),  # not a grouping of thousands
        ("10", "12~", "The unit price could not be read."),  # the scan was hard to read here
        ("10-12", "as per 2026", "The quantity and the unit price could not be read."),
        ("0", "62", "The quantity could not be read."),
        ("10.12345", "62", "The quantity could not be read."),
        ("10", "0", "The unit price could not be read."),
    ],
)
def test_a_figure_in_doubt_is_left_blank_and_named(quantity: str, rate: str, why: str) -> None:
    [line] = read((20, "MS-10", "", quantity, "", rate)).lines
    assert line.check == why
    assert ("quantity" in why) == (line.quantity == "")
    assert ("price" in why) == (line.unit_price == "")


def test_the_printed_amount_must_agree() -> None:
    wrong, unreadable = read(
        (20, "MS-10", "", "10", "", "62", "", "558.00"), (40, "BOLT", "", "10", "", "4", "", "-")
    ).lines
    assert wrong.check == "10 at 62 is 620.00, but the document says 558.00."
    assert unreadable.check is None


def test_a_tax_rate_over_a_hundred_is_not_a_rate() -> None:
    [line] = read((20, "MS-10", "", "10", "", "62", "1800")).lines
    assert line.tax_rate == ""


def test_a_description_goes_on_below_and_the_total_ends_the_table() -> None:
    found = read(
        (20, "MS-10", "MS rod", "10", "", "62"),
        (32, "", "bright"),
        (60, "", "Free samples"),
        (72, "Total", "", "10", "", "", "", "620"),
        (92, "Packing", "", "1", "", "50"),
    )
    [line] = found.lines
    assert (line.description, line.text) == ("MS rod bright", "MS-10  MS rod  10  62 / bright")
    assert found.not_read == [(1, "Free samples")]


def test_an_item_named_total_is_an_item() -> None:
    assert [x.item for x in read((20, "Total station", "", "1", "", "900")).lines] == [
        "Total station"
    ]


def test_what_stands_between_two_lines_is_reported() -> None:
    found = read(
        (20, "Rods"),
        (40, "MS-10", "", "10", "", "62"),
        (60, "BOLT", "as agreed"),
        (80, "NUT", "", "10", "", "1"),
        (100, "Thank you"),
    )
    assert [x.item for x in found.lines] == ["MS-10", "NUT"]
    assert found.not_read == [(1, "Rods"), (1, "BOLT  as agreed")]


def test_an_amount_left_at_the_end_of_a_page_is_reported() -> None:
    found = read((20, "MS-10", "", "10", "", "62"), (40, "Packing", "", "", "", "", "", "500"))
    assert found.not_read == [(1, "Packing  500")]


def test_the_next_page_keeps_the_titles_until_a_total() -> None:
    first = words(HEAD, (20, "MS-10", "", "10", "", "62"))
    second = words((20, "", "bright"), (40, "BOLT", "", "5", "", "4"), (60, "Total"))
    third = words((20, "NUT", "", "5", "", "4"))
    found = find_lines([first, second, third, words(HEAD, (20, "PIN", "", "5", "", "4"))])
    assert [(x.page, x.item) for x in found.lines] == [(1, "MS-10"), (2, "BOLT"), (4, "PIN")]
    assert found.not_read == [(2, "bright")]
    assert found.empty_pages == [3]


def test_titles_on_two_lines_and_titles_set_close_together() -> None:
    tall = [
        Word("Item", 0, 0, 20, 10),
        Word("Unit", 100, 0, 20, 10),
        Word("price", 98, 12, 25, 10),
        Word("Qty", 200, 12, 15, 10),
        *words((30, "BOLT")),
        Word("4", 105, 30, 5, 10),
        Word("7", 205, 30, 5, 10),
    ]
    [line] = find_lines([tall]).lines
    assert (line.item, line.unit_price, line.quantity) == ("BOLT", "4", "7")

    [close] = lines_of([Word("Qty", 0, 0, 15, 10), Word("Rate", 20, 0, 20, 10)])
    assert [c.name for c in columns_in(close, TITLES)] == ["quantity", "unitPrice"]


def test_a_line_above_the_titles_is_not_part_of_them() -> None:
    page = [Word("Quotation", 0, -20, 230, 10), *words(HEAD, (20, "BOLT", "M8", "10", "", "4"))]
    [line] = find_lines([page]).lines
    assert (line.item, line.description) == ("BOLT", "M8")


def test_a_cell_across_two_titles_is_split_by_word() -> None:
    page = words(HEAD, (20, "MS-10"))
    page += [Word("10", 225, 20, 70, 10), Word("kg", 300, 20, 10, 10), Word("62", 350, 20, 10, 10)]
    [line] = find_lines([page]).lines
    assert (line.quantity, line.unit) == ("10", "kg")


@pytest.mark.parametrize("titles", [("Item", "", "Qty"), ("", "", "Qty", "", "Rate")])
def test_a_page_without_the_needed_titles_gives_nothing(titles: tuple[str, ...]) -> None:
    found = find_lines([words((0, *titles), (20, "MS-10", "", "10", "", "62")), []])
    assert (found.lines, found.empty_pages) == ([], [1, 2])


def test_a_title_named_twice_is_not_guessed() -> None:
    page = words((0, "Item", "Price", "Qty", "", "Rate"), (20, "MS-10", "", "10", "", "62"))
    assert find_lines([page]).lines == []


def test_lines_over_the_limit_are_reported_not_dropped() -> None:
    rows = [(20.0 * n, f"I{n}", "", "1", "", "5") for n in range(1, MAX_ROWS + 2)]
    found = read(*rows)
    assert len(found.lines) == MAX_ROWS
    assert found.not_read == [(1, f"I{MAX_ROWS + 1}  1  5")]
