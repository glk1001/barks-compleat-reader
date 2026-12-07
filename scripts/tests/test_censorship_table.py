"""The censorship fixes as the document's tables: their rows, dittos and HTML."""

from __future__ import annotations

from barks_fantagraphics.censorship_fixes import CensorshipFixRow
from censorship_table import (
    COLUMNS,
    DITTO_MARK,
    SECTIONS,
    TITLE,
    document_html,
    page_panel,
    row_cells,
    table_sections,
)

LABELS = [column.label for column in COLUMNS]
FROM = "[blue cap]"
TO = "[red cap]"


def _fix(**changed: str | int) -> CensorshipFixRow:
    values: dict[str, str | int] = {
        "volume": 7,
        "image": "033",
        "fanta_page": "20",
        "comic_page": "20",
        "panel": "3",
        "story": "Lost in the Andes!",
        "error_type": "censorship",
        "change_from": FROM,
        "change_to": TO,
    }
    return CensorshipFixRow(**(values | changed))  # ty: ignore[invalid-argument-type]


def _cells(row: CensorshipFixRow, above: CensorshipFixRow | None) -> dict[str, str]:
    return dict(zip(LABELS, row_cells(row, above), strict=True))


class TestPagePanel:
    def test_a_page_and_its_panel_are_joined(self) -> None:
        assert page_panel(_fix(comic_page="11", panel="5")) == "11-5"

    def test_two_panels_follow_the_page(self) -> None:
        assert page_panel(_fix(comic_page="6", panel="7,8")) == "6-7,8"

    def test_a_whole_page_is_the_page_alone(self) -> None:
        assert page_panel(_fix(comic_page="3", panel="")) == "3"

    def test_a_whole_story_is_blank(self) -> None:
        assert page_panel(_fix(comic_page="", panel="")) == ""


class TestRowCells:
    def test_a_row_with_none_above_is_written_in_full(self) -> None:
        assert row_cells(_fix(), None) == [
            "7",
            "033",
            "20",
            "20-3",
            "Lost in the Andes!",
            FROM,
            TO,
        ]

    def test_what_repeats_the_row_above_takes_a_ditto_and_the_volume_a_blank(self) -> None:
        cells = _cells(_fix(panel="4"), _fix())

        assert cells == {
            "Volume": "",
            "Image": DITTO_MARK,
            "Fanta Page": DITTO_MARK,
            "Page-Panel": "20-4",
            "Story": DITTO_MARK,
            "Change From": DITTO_MARK,
            "Change To": DITTO_MARK,
        }

    def test_the_page_and_panel_are_written_even_when_they_repeat(self) -> None:
        assert _cells(_fix(), _fix())["Page-Panel"] == "20-3"

    def test_a_value_that_differs_is_written(self) -> None:
        cells = _cells(_fix(image="034", change_to="other"), _fix())

        assert cells["Image"] == "034"
        assert cells["Change To"] == "other"
        assert cells["Change From"] == DITTO_MARK

    def test_a_change_shared_with_another_story_is_written_again(self) -> None:
        cells = _cells(_fix(story="Voodoo Hoodoo"), _fix())

        assert cells["Story"] == "Voodoo Hoodoo"
        assert cells["Change From"] == FROM
        assert cells["Change To"] == TO

    def test_a_blank_under_a_blank_takes_no_ditto(self) -> None:
        whole_story = _fix(image="", fanta_page="", comic_page="", panel="")

        cells = _cells(whole_story, whole_story)

        assert cells["Image"] == ""
        assert cells["Fanta Page"] == ""


class TestTableSections:
    def test_each_kind_of_fix_is_a_table_in_the_listed_order_numbered_through(self) -> None:
        error, censored, another = _fix(error_type="error"), _fix(), _fix(panel="9")

        sections = table_sections([error, censored, another])

        assert [section.heading for section in sections] == [heading for _, heading in SECTIONS]
        assert sections[0].rows == ((0, censored), (1, another))
        assert sections[1].rows == ((2, error),)

    def test_a_kind_with_no_fixes_has_no_table(self) -> None:
        (section,) = table_sections([_fix(error_type="error")])

        assert section.heading == dict(SECTIONS)["error"]

    def test_an_unlisted_kind_gets_a_table_under_its_own_name_so_no_row_is_dropped(self) -> None:
        odd = _fix(error_type="oddity")

        sections = table_sections([odd, _fix()])

        assert [section.heading for section in sections] == [dict(SECTIONS)["censorship"], "oddity"]
        assert sections[1].rows == ((1, odd),)


class TestDocumentHtml:
    def test_it_has_the_title_and_each_table_under_its_heading_the_later_ones_on_new_pages(
        self,
    ) -> None:
        html = document_html(table_sections([_fix(), _fix(error_type="error")]))

        assert f"<h1>{TITLE}</h1>" in html
        assert html.count("<section>") == 1
        assert html.count('<section class="new-page">') == 1
        assert html.index("Censorship Fixes</h2>") < html.index("Printing and Coloring Fixes</h2>")

    def test_every_row_has_its_number_as_its_id(self) -> None:
        html = document_html(table_sections([_fix(), _fix(panel="4"), _fix(error_type="error")]))

        assert [f'<tr id="row-{n}"' in html for n in range(3)] == [True] * 3

    def test_a_row_that_starts_a_page_is_marked_and_written_in_full(self) -> None:
        sections = table_sections([_fix(), _fix(panel="4")])

        continued = document_html(sections)
        broken = document_html(sections, page_starts=[1])

        assert '<tr id="row-1"><td class="volume"></td>' in continued
        assert '<tr id="row-1" class="page-start"><td class="volume">7</td>' in broken
        assert broken.count("Lost in the Andes!") == 2  # noqa: PLR2004

    def test_the_first_row_of_a_table_never_dittos_the_table_before(self) -> None:
        html = document_html(table_sections([_fix(), _fix(error_type="error")]))

        assert html.count("Lost in the Andes!") == 2  # noqa: PLR2004

    def test_the_two_change_columns_have_classes_of_their_own_to_be_coloured_by(self) -> None:
        html = document_html(table_sections([_fix()]))

        assert f'<td class="change change-from">{FROM}</td>' in html
        assert f'<td class="change change-to">{TO}</td>' in html
        assert '<th class="change change-from">Change From</th>' in html
        assert '<th class="change change-to">Change To</th>' in html

    def test_a_cell_s_markup_is_escaped(self) -> None:
        html = document_html(table_sections([_fix(change_from="<b>&")]))

        assert "&lt;b&gt;&amp;" in html
