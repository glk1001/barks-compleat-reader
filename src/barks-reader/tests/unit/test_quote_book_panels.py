"""Tests for a quote book's panels and rows: what each says, and that it all fits.

The widgets are real ones, laid out in no window; what they show is the Ledger,
*Dollars and Cents*, and its own rows (``ui/ledger_rows.py``) are tested here too.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core.ledger import LedgerRow, ledger_chapters
from barks_reader.core.reader_palette import theme
from barks_reader.ui.ledger_rows import LedgerSumRow
from barks_reader.ui.quote_book_panels import QuoteBalloon, QuoteChaptersPanel, QuoteRowsPanel
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

CHAPTERS = {chapter.name: chapter for chapter in ledger_chapters()}
WAGES = CHAPTERS["Wages"]


def _said(row: LedgerSumRow) -> list[str]:
    """Return a row's texts: its words from the top, then its sums."""
    return [
        label.text
        for column in reversed(row.children)
        for label in reversed(column.children)
        if isinstance(label, Label)
    ]


def _find(chapter: str, thing: str) -> LedgerRow:
    return next(row for row in CHAPTERS[chapter].rows if row.thing == thing)


class TestASum:
    def test_it_says_what_for_who_where_and_how_much(self) -> None:
        assert _said(LedgerSumRow(_find("Wages", "shoveling snow"), 0)) == [
            "Shoveling snow",
            "MAYBE IF WE SHOVELED MORE SNOW AT FIFTY CENTS AN HOUR\u00a0—",
            "Nephews  ·  Frozen Gold, 1944",
            "50¢ an hour",
            f"{_find('Wages', 'shoveling snow').today} today",
        ]

    def test_a_share_has_no_sum_today(self) -> None:
        *_words, then = _said(LedgerSumRow(_find("Wages", "bill collecting"), 0))
        assert then == "10¢ of each dollar collected"

    def test_the_fortune_has_no_sums_at_all(self) -> None:
        row = LedgerSumRow(CHAPTERS["Scrooge's Fortune"].rows[0], 0)
        assert len(row.children) == 1

    def test_it_grows_to_hold_words_that_wrap(self) -> None:
        def height_at(width: float) -> float:
            row = LedgerSumRow(_find("Wages", "being hypnotized"), 0)
            row.width = width
            # Laid out by hand, twice: the width goes down to the labels, and their height
            # back up. Not by a tick of Kivy's clock, which runs what other tests left on it.
            for _ in range(2):
                row.do_layout()
                for column in row.children:
                    column.do_layout()
                    for label in column.children:
                        label.texture_update()
            return row.height

        assert height_at(300) > height_at(1200)


class TestABalloon:
    def test_it_is_no_wider_than_its_words(self) -> None:
        balloon = QuoteBalloon("I SCATTED CATS FOR FIFTY CENTS!")
        balloon.fit(None, 2000)
        one_line = balloon.width
        assert 0 < one_line < 2000  # noqa: PLR2004
        assert tuple(balloon.text_size) == (one_line, None)

    def test_words_too_long_for_the_row_wrap_to_its_width(self) -> None:
        balloon = QuoteBalloon("I SCATTED CATS FOR FIFTY CENTS!")
        balloon.fit(None, 2000)
        balloon.texture_update()
        one_line_high = balloon.height
        balloon.fit(None, 120)
        balloon.texture_update()
        assert balloon.width == 120  # noqa: PLR2004
        assert balloon.height > one_line_high
        balloon.fit(None, 2000)  # and back, when the window grows again
        balloon.texture_update()
        assert balloon.height == one_line_high


class TestTheChapters:
    @pytest.fixture
    def panel(self) -> QuoteChaptersPanel:
        panel = QuoteChaptersPanel()
        panel.show(tuple(CHAPTERS.values()), MagicMock())
        return panel

    def test_each_has_its_name_and_its_count(self, panel: QuoteChaptersPanel) -> None:
        said = [[label.text for label in reversed(row.children)] for row in panel.rows]
        assert said == [[c.name, str(len(c.rows))] for c in CHAPTERS.values()]

    def test_the_one_shown_is_lit_and_no_other(self, panel: QuoteChaptersPanel) -> None:
        panel.light(1, has_the_keys=True)
        panel.light(2, has_the_keys=False)
        lit = [tuple(row._ground_color.rgba) == theme().accent_selection for row in panel.rows]
        assert lit == [index == 2 for index in range(len(CHAPTERS))]  # noqa: PLR2004

    def test_a_press_says_which(self) -> None:
        panel, on_chapter = QuoteChaptersPanel(), MagicMock()
        panel.show(tuple(CHAPTERS.values()), on_chapter)
        panel.rows[4].dispatch("on_release")
        on_chapter.assert_called_once_with(4)

    def test_shown_again_the_old_rows_go(self, panel: QuoteChaptersPanel) -> None:
        panel.show(tuple(CHAPTERS.values()), MagicMock())
        assert len(panel.children) == len(panel.rows) == len(CHAPTERS)


class TestTheRows:
    def test_the_opening_lines_are_above_them_and_do_not_scroll(self) -> None:
        panel = QuoteRowsPanel()
        for chapter in (CHAPTERS["Prices"], WAGES):
            panel.show(chapter, LedgerSumRow, MagicMock())
            opening, scroll = reversed(panel.children)
            assert opening.text == chapter.opening
            (listed,) = scroll.children
            assert list(reversed(listed.children)) == panel.rows

    def test_a_press_says_which(self) -> None:
        panel, on_row = QuoteRowsPanel(), MagicMock()
        panel.show(WAGES, LedgerSumRow, on_row)
        panel.rows[7].dispatch("on_release")
        on_row.assert_called_once_with(7)

    def test_the_first_row_takes_the_list_all_the_way_up(self) -> None:
        panel = QuoteRowsPanel()
        panel.show(WAGES, LedgerSumRow, MagicMock())
        panel._scroll.scroll_y = 0.0
        panel.focus_row(0)
        assert panel._scroll.scroll_y == 1.0

    @staticmethod
    def _laid_out(view_height: float) -> QuoteRowsPanel:
        """Return a panel on a chapter whose rows are each 50 high, set out by hand."""
        panel = QuoteRowsPanel()
        panel.show(WAGES, LedgerSumRow, MagicMock())
        (listed,) = panel._scroll.children
        listed.height = 50 * len(panel.rows)
        for index, row in enumerate(panel.rows):
            row.height = 50
            row.top = listed.top - 50 * index
        panel._scroll.height = view_height
        return panel

    @pytest.mark.parametrize("place", [0, 60, 150])
    def test_a_row_is_shown_again_where_it_was_in_the_view(self, place: float) -> None:
        panel = self._laid_out(view_height=200)
        panel.focus_row(9, place)
        panel._keep_the_row()
        assert panel.place_in_view(9) == pytest.approx(place)

    @pytest.mark.parametrize(("place", "shown_at"), [(-20, 0), (180, 150)])
    def test_a_row_that_was_partly_out_of_view_is_shown_whole(
        self, place: float, shown_at: float
    ) -> None:
        panel = self._laid_out(view_height=200)
        panel.focus_row(9, place)
        panel._keep_the_row()
        assert panel.place_in_view(9) == pytest.approx(shown_at)

    def test_rows_that_all_fit_stay_at_the_top(self) -> None:
        panel = self._laid_out(view_height=50 * (len(WAGES.rows) + 1))
        panel.focus_row(9, 10)
        panel._keep_the_row()
        assert panel._scroll.scroll_y == 1.0

    def test_a_row_is_kept_there_only_until_the_reader_moves(self) -> None:
        panel = self._laid_out(view_height=200)
        for moves in (
            lambda: panel.focus_row(None),
            lambda: panel.on_touch_down(MagicMock()),
        ):
            panel.focus_row(9, 60)
            with patch.object(BoxLayout, "on_touch_down", return_value=False):
                moves()
            panel._scroll.scroll_y = 0.25
            panel._keep_the_row()
            assert panel._scroll.scroll_y == 0.25  # noqa: PLR2004

    def test_cleared_it_keeps_nothing(self) -> None:
        panel = QuoteRowsPanel()
        panel.show(WAGES, LedgerSumRow, MagicMock())
        panel.clear()
        assert panel.rows == []
        assert panel._lists == {}
        assert not panel._scroll.children
        assert not panel._opening.text
