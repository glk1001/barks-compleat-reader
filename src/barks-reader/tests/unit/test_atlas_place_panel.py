"""Tests for the atlas's place panel: the name, the counts and the rows under the map.

The widgets are real ones, laid out in no window; what they are told to show comes from
the real pins.
"""
# ruff: noqa: SLF001

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from barks_reader.core.atlas import REGIONS, Pin, build_pins
from barks_reader.core.atlas_place import place_shown
from barks_reader.core.read_state import ReadState, ReadStates
from barks_reader.core.reader_palette import theme
from barks_reader.ui import atlas_place_panel as panel_module
from barks_reader.ui.atlas_place_panel import AtlasPlacePanel, AtlasStoryRow
from barks_reader.ui.tree_view_nodes import ReadStateDot
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

PINS = build_pins()


def _pin(label: str) -> Pin:
    return next(pin for pin in PINS if pin.label == label)


ITALY = place_shown(_pin("Italy"), PINS)
GREECE = place_shown(_pin("Greece"), PINS)
AMAZON = place_shown(_pin("Amazon"), PINS)
EUROPE = place_shown(REGIONS[2], PINS)


def _whole(names: tuple[str, ...]) -> list[str]:
    """Return each name as the panel writes it, with no space a line can break at."""
    return [name.replace(" ", "\u00a0") for name in names]


@pytest.fixture
def panel() -> AtlasPlacePanel:
    return AtlasPlacePanel()


def _cells(row: AtlasStoryRow) -> list[Label]:
    """Return a row's cells, left to right."""
    return [child for child in reversed(row.children) if isinstance(child, Label)]


class TestAPin:
    def test_it_is_headed_by_the_places_name_and_its_count(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        assert panel._name.text == "Italy"
        assert panel._counts.text == ITALY.counts

    def test_it_has_a_row_for_each_story_in_order(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        assert [row.text for row in panel.rows] == [line.text for line in ITALY.stories]
        # Kivy lists a layout's children last first.
        assert list(reversed(panel._list.children)) == panel.rows

    def test_a_row_shows_the_title_and_the_year(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        title, year = _cells(panel.rows[0])
        assert title.text == ITALY.stories[0].text
        assert tuple(title.color) == pytest.approx(theme().text_title)
        assert year.text == str(ITALY.stories[0].year)
        assert year.halign == "right"
        assert year.size_hint_x is None

    def test_a_row_shows_the_name_a_story_gives_the_place_in_quotes(
        self, panel: AtlasPlacePanel
    ) -> None:
        captioned = next(
            place_shown(pin, PINS)
            for pin in PINS
            if any(line.caption for line in place_shown(pin, PINS).stories)
        )
        panel.show(captioned, MagicMock())
        at = next(at for at, line in enumerate(captioned.stories) if line.caption)
        title, caption, year = _cells(panel.rows[at])
        assert title.text == captioned.stories[at].text
        assert caption.text == f"“{captioned.stories[at].caption}”"
        assert caption.italic
        assert year.text == str(captioned.stories[at].year)

    def test_a_narrow_panel_has_the_caption_under_the_title_in_a_taller_row(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.captions_below = True
        panel.show(AMAZON, MagicMock())
        plain, captioned = panel.rows
        assert plain.height == dp(34)
        assert captioned.height == captioned.read_mark.height == dp(52)
        both = captioned.children[-1]
        assert isinstance(both, BoxLayout)
        # Kivy lists a layout's children last first.
        assert [cell.text for cell in reversed(both.children)] == [
            "A Spicy Tale",
            "“the Cura de Coco people”",
        ]

    def test_a_panel_made_narrow_lays_its_rows_out_again_with_the_ring_where_it_was(
        self, panel: AtlasPlacePanel
    ) -> None:
        on_story = MagicMock()
        panel.show(AMAZON, on_story)
        panel.focus_story(1)
        with patch.object(panel, "focus_story") as ring:
            panel.captions_below = True
        ring.assert_called_once_with(1)
        assert [row.height for row in panel.rows] == [dp(34), dp(52)]
        panel.rows[1].dispatch("on_release")
        on_story.assert_called_once_with(1)

    def test_a_panel_made_narrow_with_nothing_shown_shows_nothing(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.captions_below = True
        assert panel.rows == []

    def test_a_cells_text_is_cut_to_the_cells_width(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        title = _cells(panel.rows[0])[0]
        assert title.shorten
        title.size = (120, 30)
        assert tuple(title.text_size) == (120, 30)

    def test_the_stripe_behind_a_row_keeps_to_the_row(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        row = panel.rows[1]
        row.pos = (12, 40)
        row.size = (500, 34)
        assert tuple(row._stripe.pos) == (12, 40)
        assert tuple(row._stripe.size) == (500, 34)

    def test_the_rows_are_striped_by_turns(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        stripes = [
            tuple(row.canvas.before.children[0].rgba)  # ty: ignore[missing-union-attribute]
            for row in panel.rows[:3]
        ]
        assert stripes[0] == stripes[2] == pytest.approx(theme().row_stripe_even)
        assert stripes[1] == pytest.approx(theme().row_stripe_odd)

    def test_a_press_on_a_row_names_its_story_by_its_place_in_the_list(
        self, panel: AtlasPlacePanel
    ) -> None:
        on_story = MagicMock()
        panel.show(ITALY, on_story)
        panel.rows[2].dispatch("on_release")
        on_story.assert_called_once_with(2)


class TestTheReadMark:
    def test_a_row_ends_in_the_trees_read_mark_for_its_story(self, panel: AtlasPlacePanel) -> None:
        read = ReadStates(
            finished=frozenset({"The Prize of Pizarro"}), left_mid_way=("Lost in the Andes!",)
        )
        peru = place_shown(_pin("Peru"), PINS, read)
        panel.show(peru, MagicMock())
        lost, pizarro = panel.rows
        assert isinstance(lost.read_mark, ReadStateDot)
        assert lost.read_mark.state == ReadState.PART_READ.value == "part_read"
        assert pizarro.read_mark.state == ReadState.FINISHED.value == "finished"
        # Kivy lists a layout's children last first: the mark is at the row's right end.
        assert lost.children[0] is lost.read_mark

    def test_the_mark_of_an_unread_story_is_there_and_says_unread(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.show(ITALY, MagicMock())
        assert {row.read_mark.state for row in panel.rows} == {"unread"}

    def test_the_mark_keeps_its_own_width_and_the_rows_height(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        mark = panel.rows[0].read_mark
        assert tuple(mark.size_hint) == (None, None)
        assert (mark.width, mark.height) == (dp(20), panel.rows[0].height)

    def test_the_same_place_with_a_story_since_read_is_shown_afresh(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.show(ITALY, MagicMock())
        before = panel.rows
        read = ReadStates(finished=frozenset({"The Midas Touch"}))
        panel.show(place_shown(_pin("Italy"), PINS, read), MagicMock())
        assert panel.rows is not before
        assert [row.read_mark.state for row in panel.rows].count("finished") == 1
        assert panel._counts.text == f"{len(ITALY.stories)} stories, 1 read"


class TestARegion:
    def test_it_is_headed_by_the_regions_name_and_counts_and_has_no_rows(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.show(EUROPE, MagicMock())
        assert panel._name.text == "Europe"
        assert panel._counts.text == EUROPE.counts
        assert panel.rows == []

    def test_its_places_are_one_run_of_names(self, panel: AtlasPlacePanel) -> None:
        panel.show(EUROPE, MagicMock())
        (places,) = panel._list.children
        assert isinstance(places, Label)
        named = places.text.split(panel_module._PLACES_SEPARATOR)
        assert [name.replace("\u00a0", " ") for name in named] == list(EUROPE.places)
        assert "Aeolian Islands" in EUROPE.places

    def test_a_line_breaks_after_the_dot_between_two_names_and_nowhere_else(
        self, panel: AtlasPlacePanel
    ) -> None:
        """Not inside a name of two words, and not before the dot."""
        panel.show(EUROPE, MagicMock())
        (places,) = panel._list.children
        assert set(places.text.split(" ")) == {
            "",
            *(f"{name}\u00a0\u00a0·" for name in _whole(EUROPE.places[:-1])),
            *_whole(EUROPE.places[-1:]),
        }

    def test_the_run_wraps_to_its_width_and_is_as_tall_as_its_text(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.show(EUROPE, MagicMock())
        (places,) = panel._list.children
        places.width = 300
        assert tuple(places.text_size) == (300, None)
        places.texture_size = (300, 3 * places.font_size)
        assert places.height == 3 * places.font_size


class TestTheScrollBar:
    def test_the_rows_stop_short_of_the_bar_drawn_over_the_lists_edge(
        self, panel: AtlasPlacePanel
    ) -> None:
        """A year is at its row's right end: under the bar it could not be read."""
        left, _top, right, _bottom = panel._list.padding
        assert left == 0
        assert right > panel._scroll.bar_width


class TestShowingAnother:
    def test_another_place_takes_the_first_ones_rows_away(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        panel.show(GREECE, MagicMock())
        assert [row.text for row in panel.rows] == [line.text for line in GREECE.stories]
        assert len(panel._list.children) == len(GREECE.stories)
        panel.show(EUROPE, MagicMock())
        assert panel.rows == []
        assert len(panel._list.children) == 1

    def test_the_same_place_shown_again_keeps_its_rows(self, panel: AtlasPlacePanel) -> None:
        """The map is drawn again after a resize, with the focus where it was."""
        panel.show(ITALY, MagicMock())
        rows = list(panel.rows)
        panel.show(place_shown(_pin("Italy"), PINS), MagicMock())
        assert all(now is was for now, was in zip(panel.rows, rows, strict=True))

    def test_a_new_place_starts_at_the_top_of_its_list(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        panel._scroll.scroll_y = 0.2
        panel.show(GREECE, MagicMock())
        assert panel._scroll.scroll_y == 1.0

    def test_clearing_shows_nothing_and_lets_the_same_place_be_shown_afresh(
        self, panel: AtlasPlacePanel
    ) -> None:
        panel.show(ITALY, MagicMock())
        panel.clear()
        assert panel._name.text == ""
        assert panel._counts.text == ""
        assert panel.rows == []
        assert panel._list.children == []
        panel.show(ITALY, MagicMock())
        assert len(panel.rows) == len(ITALY.stories)


class TestTheRing:
    def test_the_ring_goes_on_the_row_of_the_story_which_is_brought_into_view(
        self, panel: AtlasPlacePanel, loguru_sink: list[str]
    ) -> None:
        panel.show(ITALY, MagicMock())
        with patch.object(panel._scroll, "scroll_into_view") as into_view:
            panel.focus_story(1)
        into_view.assert_called_once_with(panel.rows[1])
        # The row is named in the log by its title: a GUI test waits on that line.
        assert f'Nav focus on AtlasStoryRow "{ITALY.stories[1].text}".' in loguru_sink

    def test_the_ring_is_on_one_row_at_a_time(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        with (
            patch.object(panel._scroll, "scroll_into_view"),
            patch.object(panel_module, "update_focus_in_list") as ring,
        ):
            panel.focus_story(0)
            panel.focus_story(2)
        assert [each.args[1] for each in ring.call_args_list] == [0, 2]
        assert all(each.args[0] is panel.rows for each in ring.call_args_list)

    @pytest.mark.parametrize("index", [None, -1, 99])
    def test_no_story_or_one_that_is_not_there_takes_the_ring_off(
        self, panel: AtlasPlacePanel, index: int | None
    ) -> None:
        panel.show(ITALY, MagicMock())
        with (
            patch.object(panel._scroll, "scroll_into_view") as into_view,
            patch.object(panel_module, "clear_focus_in_list") as off,
            patch.object(panel_module, "update_focus_in_list") as on,
        ):
            panel.focus_story(index)
        off.assert_called_once()
        on.assert_not_called()
        into_view.assert_not_called()

    def test_the_ring_comes_off_the_rows_thrown_away(self, panel: AtlasPlacePanel) -> None:
        panel.show(ITALY, MagicMock())
        rows = list(panel.rows)
        with patch.object(panel_module, "clear_focus_in_list") as off:
            panel.show(GREECE, MagicMock())
        assert off.call_args.args[0] == rows
