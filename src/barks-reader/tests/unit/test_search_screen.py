# ruff: noqa: SLF001
# cspell:ignore scroge

from __future__ import annotations

from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, ClassVar, cast
from unittest.mock import MagicMock, patch

import pytest
from barks_fantagraphics.barks_tags import TagGroups, Tags
from barks_fantagraphics.barks_titles import ENUM_TO_STR_TITLE, Titles
from barks_fantagraphics.search_evaluate import Suggestion, WordQueryResult
from barks_fantagraphics.search_filters import SearchFilter
from barks_fantagraphics.search_results import PageInfo, SpeechInfo, TitleInfo
from barks_fantagraphics.search_terms import TermMatches
from barks_fantagraphics.tag_query import ParsedTagQuery, TagMatch, TagSelection
from barks_reader.core import log_markers, reader_utils
from barks_reader.core.all_search import (
    AllSearchResult,
    HandOff,
    MoreRow,
    Section,
    SectionKind,
    TagRow,
    TitleRow,
    WikiRow,
    WikiState,
)
from barks_reader.core.image_selector import ImageInfo
from barks_reader.core.keys import KEY_ESCAPE
from barks_reader.core.search_chip_row import ChipRow
from barks_reader.core.search_focus import FocusArea, RowPart, SearchFocus, SearchScreenMode
from barks_reader.ui import reader_keyboard_nav, search_said_by, search_screen, search_widgets
from barks_reader.ui.search_said_by import SaidByFilter
from barks_reader.ui.search_screen import SearchScreen
from barks_reader.ui.search_widgets import (
    COVER_ROW_TEXT,
    SearchBoxColumn,
    SearchModeContent,
    _NoticeLabel,
    _PlusButton,
    _QueryRowButton,
    _SearchResultButton,
    _SuggestionButton,
    _TagQueryChip,
    _TagRow,
    _WordRow,
    story_row,
)
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from okf_reader.core.search import SearchHit
from unit_helpers import FakeSpeakerList, press, run_at_once, stand_in_chip

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Iterator
    from contextlib import AbstractContextManager

    from kivy.uix.widget import Widget


def _make_bare_screen() -> SearchScreen:
    """Create a SearchScreen without its layout, for exercising individual methods.

    The picks, filters and chip rows are the ones `_init_picks_and_filters` makes. The
    rest of `__init__` needs the kv layout, so what a test reads of it is set here or
    by the test.
    """
    with patch.object(SearchScreen, "__init__", lambda _self, *_a, **_kw: None):
        screen = SearchScreen.__new__(SearchScreen)
    # The keyboard: not on the screen, as a screen starts.
    screen._focus = SearchFocus()
    # The word search's typed-query state, which every word path reads: none yet.
    screen._word_query = ""
    screen._word_query_result = None
    screen._box_query = ""

    # The speaker filter, as the screen's own start makes it (`_make_said_by`): anyone;
    # its chip's row over a stand-in layout, its chip a stand-in too; an index with
    # no speakers, so no chip shows (`_offer_speakers` gives it some); and its list, a
    # stand-in. It is handed the screen's search and methods by way of `late`, which
    # looks each up when the filter calls it: a test may stub the screen's search, or
    # a method the filter reads, after the screen is made.
    def late(name: str) -> Callable[..., Any]:
        def call(*args: object) -> object:
            return getattr(screen, name)(*args)

        return call

    def late_speakers() -> object:
        return screen._search.get_speakers()

    late_search = SimpleNamespace(get_speakers=late_speakers)
    with (
        patch.object(search_said_by, "_make_said_by_chip", stand_in_chip),
        patch.object(search_said_by, "ReaderDropDown", FakeSpeakerList),
        patch.object(screen, "_search", late_search, create=True),
        patch.object(screen, "_searched_for_said_by", late("_searched_for_said_by")),
        patch.object(screen, "_find_word_stories", late("_find_word_stories")),
        patch.object(screen, "_rerun_word_results", late("_rerun_word_results")),
    ):
        screen._said_by = screen._make_said_by(MagicMock())
    screen._said_by._offered = []
    # The picks and filters, and their chip rows, as the screen's own start sets them:
    # over stand-in layouts and chips, with the test's eras.
    with (
        patch.object(SearchScreen, "ids", MagicMock()),
        patch.object(SearchScreen, "_make_scope_chip", staticmethod(_live_chip)),
        patch.object(search_screen, "_make_basket_chip", _live_chip),
        patch.object(search_screen, "_make_era_chip", _live_chip),
        patch.object(search_screen, "CHRONO_YEAR_RANGES", ERA_RANGES),
    ):
        screen._init_picks_and_filters()
    # The tag list's groups, and its open subgroup: none.
    screen._tag_chip_groups = set()
    screen._open_subgroup = None
    # The mode on screen, as a screen starts.
    screen._active_mode = "Title"
    # Each mode's last-opened result row: none yet.
    screen._selected_result_buttons = {}
    # The background's rotation: none running. No listener: it changes nothing.
    screen._listed_titles = {}
    screen._search_result_titles = []
    screen._image_change_event = None
    screen.on_search_results_title_changed = None
    return screen


ERA_RANGES = ((1942, 1946), (1951, 1954))
PIRATE_GOLD = Titles.DONALD_DUCK_FINDS_PIRATE_GOLD  # submitted 1942
HELMET = Titles.GOLDEN_HELMET_THE  # submitted 1951


def _live_chip(value: str, label: str) -> MagicMock:
    """Return a stand-in chip whose trigger_action releases it, as a Kivy button's does."""
    chip = stand_in_chip(value, label)
    chip.trigger_action.side_effect = lambda duration=0: press(chip)  # noqa: ARG005
    return chip


# What adopting the remote's focus leaves on a screen before any key: the nav on, no
# exit or focus request, every index at its first entry, the word results on their
# title column, and no result button selected.
_NAV_ADOPTED: dict[str, object] = {
    "on_request_nav_focus": None,
    "_nav_on_exit_request": None,
    "_selected_result_buttons": {},
}


@contextmanager
def _bare_screen(
    ids: object | None = None,
    *patches: AbstractContextManager[object],
    nav: str | None = None,
    **state: object,
) -> Generator[SearchScreen]:
    """Yield a bare screen with its Kivy ids and image-change timer stubbed at class level.

    A screen made without __init__ has no property storage, so `ids` cannot be
    assigned on the instance; shadowing the descriptor on the class does, with `ids`
    or a MagicMock. Any further `patches` are entered too. With `nav`, the screen is
    as adopting the remote's focus leaves it (`_NAV_ADOPTED`), focused on that area.
    `state` is set on the screen last, so it overrides; a name starting `focus_` is a
    field of the screen's `SearchFocus` (`focus_chip_index=2`).
    """
    with ExitStack() as stack:
        stack.enter_context(patch.object(SearchScreen, "ids", MagicMock() if ids is None else ids))
        stack.enter_context(patch.object(SearchScreen, "_cancel_image_change_event"))
        for extra in patches:
            stack.enter_context(extra)
        bare = _make_bare_screen()
        if nav is not None:
            # In place: the speaker filter holds the same focus.
            bare._focus.active = True
            bare._focus.area = FocusArea(nav)
        attrs = {**_NAV_ADOPTED, **state} if nav is not None else state
        for name, value in attrs.items():
            if name.startswith("focus_"):
                setattr(bare._focus, name.removeprefix("focus_"), value)
            else:
                setattr(bare, name, value)
        yield bare


# What the speaker list counts in `_pick_speaker`: anyone, then Donald and Scrooge.
_SPEAKER_COUNTS = [("", 3), ("Donald", 2), ("Scrooge", 1)]


def _offer_speakers(screen: SearchScreen, speaker: str = "") -> None:
    """Give the screen Donald and Scrooge to offer, with `speaker` picked, and show its chip.

    The chip shows only while a word search is listed: set its word or query first.
    """
    screen._said_by._offered = ["Donald", "Scrooge"]
    screen._said_by.speaker = speaker
    screen._said_by.show()


def _said_by_chip(screen: SearchScreen) -> MagicMock:
    [chip] = screen._said_by.row.chips
    return cast("MagicMock", chip)


def _pick_speaker(screen: SearchScreen, speaker: str) -> None:
    """Open the speaker list from its chip, as a click does, and click `speaker`'s row."""
    with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
        press(_said_by_chip(screen))
    speaker_list = cast("FakeSpeakerList", screen._said_by.dropdown)
    [row] = [r for r in speaker_list.rows if r.value == speaker]
    row.dispatch("on_release")


def _fake_row(row_index: int) -> _SearchResultButton:
    """Return a stand-in result button with just the fields `_mark_result_selected` reads."""
    return cast("_SearchResultButton", SimpleNamespace(selected=False, row_index=row_index))


def _press_at(widget: Widget, x: float, y: float) -> bool:
    touch = MagicMock(x=x, y=y, pos=(x, y), is_mouse_scrolling=False, ud={}, button="left")
    return bool(widget.on_touch_down(touch))


def test_a_chip_stack_is_as_tall_as_its_rows_and_a_members_stack_sits_in() -> None:
    stack = search_widgets._chip_stack()
    assert stack.padding == [dp(2)] * 4
    stack.add_widget(Button(size_hint_y=None, height=dp(30)))
    stack.add_widget(Button(size_hint_y=None, height=dp(30)))
    stack.do_layout()
    assert stack.height == stack.minimum_height == dp(30) * 2 + dp(4) + dp(2) * 2

    assert search_widgets._chip_stack(indent=dp(22)).padding == [dp(24), dp(2), dp(2), dp(2)]


class TestTheTitleBoxOnTheSpread:
    """The title search's box column, through the layouts the window goes between."""

    ROW = dp(search_widgets.SEARCH_BOX_ROW_HEIGHT_DP)

    @staticmethod
    def _mode(*, stacked: bool) -> tuple[BoxLayout, SearchBoxColumn, BoxLayout]:
        """Build a mode as the kv rule does: the box column and the results panel."""
        mode = BoxLayout(size=(800, 1000), pos=(0, 0), spacing=dp(12))
        column = SearchBoxColumn(orientation="vertical", stacked=stacked)
        panel = BoxLayout()
        mode.add_widget(column)
        mode.add_widget(panel)
        TestTheTitleBoxOnTheSpread._lay_out(mode, column, panel, stacked=stacked)
        return mode, column, panel

    @staticmethod
    def _lay_out(
        mode: BoxLayout, column: SearchBoxColumn, panel: BoxLayout, *, stacked: bool
    ) -> None:
        """Switch the mode as the kv rules do on a change of layout, and lay it out."""
        column.stacked = stacked
        mode.orientation = "vertical" if stacked else "horizontal"
        beside = 1 - search_widgets.TITLE_BOX_WIDTH_BESIDE_RESULTS
        panel.size_hint = (1, 1) if stacked else (beside, 1)
        mode.do_layout()

    def test_stacked_from_the_start_it_is_a_row_high_at_the_top(self) -> None:
        mode, column, panel = self._mode(stacked=True)

        assert column.height == self.ROW
        assert column.top == mode.top
        assert column.width == mode.width
        assert panel.height == mode.height - self.ROW - dp(12)

    def test_beside_its_results_it_is_as_tall_as_they_are(self) -> None:
        mode, column, panel = self._mode(stacked=False)

        assert column.height == panel.height == mode.height
        assert column.width < panel.width

    def test_back_on_the_spread_it_is_a_row_high_again(self) -> None:
        """The fault: the single page's height stayed, and the box was drawn off its slot."""
        mode, column, panel = self._mode(stacked=False)
        assert column.height == mode.height

        self._lay_out(mode, column, panel, stacked=True)

        assert column.height == self.ROW
        assert column.top == mode.top
        assert panel.height == mode.height - self.ROW - dp(12)

    def test_a_height_left_by_a_hidden_single_page_does_not_stay(self) -> None:
        """Hidden, the mode is sized (0, 0): the column was left no height at all."""
        mode, column, panel = self._mode(stacked=False)
        mode.size = (0, 0)
        mode.do_layout()
        assert column.height == 0

        mode.size = (800, 1000)
        self._lay_out(mode, column, panel, stacked=True)

        assert column.height == self.ROW

    def test_back_on_the_single_page_it_stretches_again(self) -> None:
        mode, column, panel = self._mode(stacked=True)

        self._lay_out(mode, column, panel, stacked=False)

        assert column.height == panel.height == mode.height


class TestAHiddenModeTakesNoPresses:
    """Hidden, a mode's era chips wrap into a column over the shown mode's stories."""

    @staticmethod
    def _content_with_a_chip(*, shown: bool) -> tuple[SearchModeContent, list[str]]:
        content = SearchModeContent(shown=shown)
        chip = Button(text="1942-46", size_hint=(None, None), pos=(860, 189), size=(90, 30))
        pressed: list[str] = []
        chip.bind(on_press=lambda b: pressed.append(b.text))
        content.add_widget(chip)
        return content, pressed

    def test_a_press_on_a_hidden_mode_s_chip_passes_to_the_shown_mode(self) -> None:
        content, pressed = self._content_with_a_chip(shown=False)
        assert _press_at(content, 905, 204) is False  # left for the widgets beneath
        assert pressed == []

    def test_a_press_on_a_shown_mode_s_chip_presses_it(self) -> None:
        content, pressed = self._content_with_a_chip(shown=True)
        assert _press_at(content, 905, 204) is True
        assert pressed == ["1942-46"]

    @pytest.mark.parametrize(
        ("mode", "shown"),
        [
            ("All", [True, False, False, False]),
            ("Title", [False, True, False, False]),
            ("Tag", [False, False, True, False]),
            ("Word", [False, False, False, True]),
        ],
    )
    def test_set_mode_shows_only_its_own_content(self, mode: str, shown: list[bool]) -> None:
        contents = [SearchModeContent(shown=False) for _ in range(4)]
        ids = _Ids(
            dict(
                zip(
                    (
                        "all_search_content",
                        "title_search_content",
                        "tag_search_content",
                        "word_search_content",
                    ),
                    contents,
                    strict=True,
                )
            )
        )
        with _bare_screen(
            ids, patch.object(SearchScreen, "_refresh_tag_scope"), _all_panel=MagicMock()
        ) as screen:
            screen.set_mode(mode)
        assert [content.shown for content in contents] == shown

    def test_a_mode_that_is_none_of_the_four_is_refused(self, loguru_sink: list[str]) -> None:
        """Not taken silently: it hid them all, and the next key raised far from the cause."""
        with _bare_screen() as screen, pytest.raises(ValueError, match="Words"):
            screen.set_mode("Words")
        assert screen._active_mode == "Title"
        assert log_markers.SEARCH_MODE_SET.format(mode="Words") not in loguru_sink

    def test_the_modes_are_the_words_the_tree_and_the_log_use(self, loguru_sink: list[str]) -> None:
        assert [str(mode) for mode in SearchScreenMode] == ["All", "Title", "Tag", "Word"]
        with _bare_screen(None, patch.object(SearchScreen, "_refresh_tag_scope")) as screen:
            screen.set_mode("Word")
        assert screen._active_mode is SearchScreenMode.WORD
        assert log_markers.SEARCH_MODE_SET.format(mode=SearchScreenMode.WORD) in loguru_sink


_CLEARS = {
    SearchScreenMode.ALL: "on_all_clear",
    SearchScreenMode.TITLE: "on_title_clear",
    SearchScreenMode.TAG: "on_tag_clear",
    SearchScreenMode.WORD: "on_word_clear",
}


def _clear_of(screen: SearchScreen, mode: SearchScreenMode) -> MagicMock:
    """Return `mode`'s Clear, patched on the class by the fixture below."""
    clear = getattr(screen, _CLEARS[mode])
    assert isinstance(clear, MagicMock)
    return clear


class TestTheBarsSearchStartsAfresh:
    """The bar's Search clears the search the tree then shows, as its Clear button does."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            None,
            patch.object(SearchScreen, "_refresh_tag_scope"),
            patch.object(SearchScreen, "_rotate_background"),
            *(patch.object(SearchScreen, name) for name in _CLEARS.values()),
            _all_panel=MagicMock(),
        ) as screen:
            yield screen

    @pytest.mark.parametrize("mode", list(SearchScreenMode))
    def test_the_search_shown_next_is_cleared_by_its_own_clear(
        self, screen: SearchScreen, mode: SearchScreenMode
    ) -> None:
        screen.clear_the_next_search_shown()
        screen.set_mode(mode)
        for each in SearchScreenMode:
            assert _clear_of(screen, each).call_count == (each == mode), each

    def test_only_once(self, screen: SearchScreen) -> None:
        """Search in the tree, and Go Back, show a search as it was left."""
        screen.clear_the_next_search_shown()
        screen.set_mode(SearchScreenMode.WORD)
        screen.set_mode(SearchScreenMode.TAG)
        screen.set_mode(SearchScreenMode.WORD)
        _clear_of(screen, SearchScreenMode.WORD).assert_called_once_with(take_keys=False)
        _clear_of(screen, SearchScreenMode.TAG).assert_not_called()

    def test_without_it_nothing_is_cleared(self, screen: SearchScreen) -> None:
        for mode in SearchScreenMode:
            screen.set_mode(mode)
        for mode in SearchScreenMode:
            _clear_of(screen, mode).assert_not_called()


def test_the_screen_s_docstring_is_its_own() -> None:
    """Written after its class attributes, it was a stray string and __doc__ was None."""
    assert SearchScreen.__doc__
    assert "Bottom view screen for search" in SearchScreen.__doc__


class TestMarkResultSelected:
    """The last-opened result row stays highlighted (mouse or keyboard) until superseded."""

    def test_marks_button_and_records_index(self) -> None:
        screen = _make_bare_screen()
        row = _fake_row(2)

        screen._mark_result_selected(row)

        assert row.selected is True
        assert screen._selected_result_buttons == {"Title": row}
        assert screen._last_activated_result is row
        assert screen._last_activated_word_sub_focus == "title"

    def test_selecting_another_row_clears_the_previous(self) -> None:
        screen = _make_bare_screen()
        first, second = _fake_row(0), _fake_row(1)

        screen._mark_result_selected(first)
        screen._mark_result_selected(second)

        assert first.selected is False
        assert second.selected is True
        assert screen._selected_result_buttons == {"Title": second}
        assert screen._last_activated_result is second

    def test_each_mode_keeps_its_own_last_opened_row(self) -> None:
        """A list built in one mode clears no mark of another, and leaves none marked twice."""
        screen = _make_bare_screen()
        title_row, tag_row, next_title_row = _fake_row(0), _fake_row(1), _fake_row(2)

        screen._mark_result_selected(title_row)
        screen._active_mode = "Tag"
        screen._populate_title_results(BoxLayout(), [], MagicMock(), mode=SearchScreenMode.TAG)
        screen._mark_result_selected(tag_row)
        assert (title_row.selected, tag_row.selected) == (True, True)

        screen._active_mode = "Title"
        screen._mark_result_selected(next_title_row)
        assert (title_row.selected, tag_row.selected, next_title_row.selected) == (
            False,
            True,
            True,
        )

    def test_a_list_built_again_forgets_its_own_last_opened_row(self) -> None:
        screen = _make_bare_screen()
        screen._selected_result_buttons = {"Title": _fake_row(0), "Tag": _fake_row(1)}
        screen._populate_title_results(BoxLayout(), [], MagicMock(), mode=SearchScreenMode.TITLE)
        assert list(screen._selected_result_buttons) == ["Tag"]

    def test_each_story_listed_is_a_story_row_with_its_pages_and_its_press(self) -> None:
        """A cover among them is told as the All list tells it: one maker for every list."""
        screen = _make_bare_screen()
        layout = BoxLayout()
        on_select = MagicMock()
        pages = {"The Golden Helmet": "3-4,7", COVER_TITLE: ""}
        with patch.object(screen, "_mark_result_selected") as marked:
            screen._populate_title_results(
                layout,
                ["The Golden Helmet", COVER_TITLE],
                on_select,
                pages.__getitem__,
                mode=SearchScreenMode.TAG,
            )
            story, cover = reversed(layout.children)
            cover.dispatch("on_release")
        assert (story.text, story.detail, story.is_cover, story.row_index) == (
            "The Golden Helmet",
            "FC 408, 1952, p 3-4,7",
            False,
            0,
        )
        assert (cover.text, cover.detail, cover.is_cover, cover.row_index) == (
            COVER_ROW_TEXT,
            "CS 104, 1949",
            True,
            1,
        )
        marked.assert_called_once_with(cover)
        on_select.assert_called_once_with(COVER_TITLE)


COVER_TITLE = "(Comics and Stories #104 Cover)"


class TestStoryRow:
    """A story's row, the same in the title, tag and All lists."""

    def test_a_story_says_its_title_and_faintly_its_issue_and_year(self) -> None:
        row = story_row("The Golden Helmet", 4)
        assert (row.text, row.detail) == ("The Golden Helmet", "FC 408, 1952")
        assert row.row_index == 4  # noqa: PLR2004 — the place handed in
        assert not row.is_cover
        assert not row.disabled

    def test_a_cover_says_only_that_it_is_one(self) -> None:
        """Told by the title its display title is, parentheses off: not by the text alone."""
        row = story_row(COVER_TITLE, 0)
        assert (row.text, row.detail) == (COVER_ROW_TEXT, "CS 104, 1949")
        assert row.is_cover

    def test_the_pages_a_story_lists_come_after_its_issue_and_year(self) -> None:
        assert story_row("The Golden Helmet", 0, "3-4,7").detail == "FC 408, 1952, p 3-4,7"

    def test_a_row_that_is_no_story_says_what_it_was_given(self) -> None:
        row = story_row("None in 1942-46", 0)
        assert (row.text, row.detail, row.is_cover) == ("None in 1942-46", "", False)


class TestWordList:
    """The word box lists what the search facade matches (the rules: test_search_terms.py)."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            _search=MagicMock(),
        ) as bare:
            yield bare

    @staticmethod
    def _rows(screen: SearchScreen) -> list[Any]:
        return [c.args[0] for c in screen.ids.word_chips_layout.add_widget.call_args_list]

    def test_the_facade_s_words_are_the_rows(self, screen: SearchScreen) -> None:
        screen._search.get_words_matching.return_value = TermMatches(["don", "abandon"], 2)
        with patch.object(screen, "_on_word_chip_selected") as picked:
            screen.on_word_search_text("don")
        screen._search.get_words_matching.assert_called_once_with("don")
        assert [r.word_button.text for r in self._rows(screen)] == ["don", "abandon"]
        assert [r.plus_button.text for r in self._rows(screen)] == ["+", "+"]
        picked.assert_not_called()

    def test_a_lone_match_is_picked(self, screen: SearchScreen) -> None:
        screen._search.get_words_matching.return_value = TermMatches(["airline"], 1)
        with patch.object(screen, "_on_word_chip_selected") as picked:
            screen.on_word_search_text("airline")
        picked.assert_called_once_with("airline")

    def test_a_capped_list_ends_with_a_disabled_count_row(self, screen: SearchScreen) -> None:
        screen._search.get_words_matching.return_value = TermMatches(["gold", "golden"], 40)
        screen.on_word_search_text("gol")
        rows = self._rows(screen)
        assert [r.disabled for r in rows] == [False, False, True]
        assert rows[-1].text.startswith("... 38 more")

    def test_the_keyboard_walk_skips_the_count_row(self, screen: SearchScreen) -> None:
        words = [_SearchResultButton(text=w) for w in ("gold", "golden")]
        more = _SearchResultButton(text="... 38 more", disabled=True)
        screen.ids.word_chips_layout.children = [more, *reversed(words)]  # Kivy: last first
        assert screen._get_word_chip_buttons() == words


def _found(*titles: str) -> dict[str, TitleInfo]:
    speech = SpeechInfo("1", 1, "GOLD!", "GOLD!")
    return {t: TitleInfo(1, {"001": PageInfo("3", [speech])}) for t in titles}


def _said_in(stories: dict[str, list[str]]) -> dict[str, TitleInfo]:
    """Return found stories, each with a found bubble said by each speaker it names."""
    return {
        title: TitleInfo(
            1,
            {
                "001": PageInfo(
                    "3",
                    [
                        SpeechInfo(str(i), 1, "GOLD!", "GOLD!", speaker=speaker)
                        for i, speaker in enumerate(speakers)
                    ],
                )
            },
        )
        for title, speakers in stories.items()
    }


class TestTypedQuery:
    """Query syntax, or text no word matches, runs as a query from the word box."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="input",
            _active_mode="Word",
            _search=MagicMock(),
            _selected_word="",
            _word_search_results=[],
        ) as bare:
            yield bare

    @staticmethod
    def _rows(screen: SearchScreen) -> list[Any]:
        return [c.args[0] for c in screen.ids.word_chips_layout.add_widget.call_args_list]

    def _run(self, screen: SearchScreen, query: str, result: WordQueryResult) -> list[Any]:
        screen._search.run_word_query.return_value = result
        screen._run_word_query(query)
        return self._rows(screen)

    @pytest.mark.parametrize(
        ("text", "matches"),
        [("gold -mine", TermMatches([], 0)), ("gold mine", TermMatches([], 0))],
    )
    def test_a_query_is_offered_as_the_first_row(
        self, screen: SearchScreen, text: str, matches: TermMatches
    ) -> None:
        screen._search.get_words_matching.return_value = matches
        screen.on_word_search_text(text)
        (row,) = self._rows(screen)
        assert isinstance(row, _QueryRowButton)
        assert row.text == f"Search for:  {text}"
        assert screen._box_query == text

    def test_query_syntax_is_offered_above_the_words_it_matches_and_none_is_picked(
        self, screen: SearchScreen
    ) -> None:
        screen._search.get_words_matching.return_value = TermMatches(["g.i."], 1)
        with patch.object(screen, "_on_word_chip_selected") as picked:
            screen.on_word_search_text("g*")
        assert [type(r) for r in self._rows(screen)] == [_QueryRowButton, _WordRow]
        picked.assert_not_called()

    def test_plain_words_that_match_are_not_a_query(self, screen: SearchScreen) -> None:
        screen._search.get_words_matching.return_value = TermMatches(["gold", "golden"], 2)
        screen.on_word_search_text("gold")
        assert not any(isinstance(r, _QueryRowButton) for r in self._rows(screen))
        assert screen._box_query == ""

    def test_return_in_the_box_runs_the_query_and_hands_on_the_keyboard(
        self, screen: SearchScreen
    ) -> None:
        screen._box_query = "gold -mine"
        with (
            patch.object(screen, "_run_word_query") as run,
            patch.object(screen, "_focus_after_query") as focus,
        ):
            screen.on_search_input_enter()
        run.assert_called_once_with("gold -mine")
        focus.assert_called_once_with()

    def test_a_query_lists_its_stories_with_counts_notices_and_suggestions(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        result = WordQueryResult(
            title_dict=_found(ENUM_TO_STR_TITLE[HELMET]),
            hit_counts={ENUM_TO_STR_TITLE[HELMET]: 2},
            notices=('"the" is too common to search for; left out.',),
            suggestions=(Suggestion("scroge", "Scrooge"), Suggestion("scroge", "scrounge")),
        )
        rows = self._run(screen, "the gold scroge", result)

        screen._search.run_word_query.assert_called_once_with(
            "the gold scroge", speaker=None, search_filter=None
        )
        assert [type(r) for r in rows] == [
            _QueryRowButton,
            _NoticeLabel,
            _NoticeLabel,
            _SuggestionButton,
            _SuggestionButton,
        ]
        assert rows[0].selected
        assert rows[1].text == '"the" is too common to search for; left out.'
        assert rows[2].text == 'Did you mean, for "scroge":'
        assert [r.suggestion.spelling for r in rows[3:]] == ["Scrooge", "scrounge"]
        assert screen._word_search_results[0][2] == f"{ENUM_TO_STR_TITLE[HELMET]}, 3 (2)"
        assert loguru_sink[-4:] == [
            log_markers.WORD_QUERY_NOTICE.format(
                notice='"the" is too common to search for; left out.'
            ),
            log_markers.WORD_SUGGESTIONS.format(word="scroge", spellings="Scrooge, scrounge"),
            log_markers.SEARCH_WORD_RESULTS.format(count=1),
            log_markers.WORD_QUERY_RUN.format(text="the gold scroge", count=1),
        ]

    def test_text_that_does_not_parse_says_so_and_lists_the_literal_search(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        notice = "a bracket is not closed: searched for the text as it stands."
        result = WordQueryResult(
            title_dict=_found("Story A"),
            notices=(notice,),
            used_literal_fallback=True,
            error="a bracket is not closed",
            error_position=0,
        )
        rows = self._run(screen, "(gold", result)
        assert [r.text for r in rows[1:]] == [notice]
        assert (
            log_markers.WORD_QUERY_FALLBACK.format(text="(gold", error="a bracket is not closed")
            in loguru_sink
        )

    def test_a_query_that_cannot_run_shows_why(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        rows = self._run(screen, "tag:andes", WordQueryResult(error="needs a word"))
        assert [r.text for r in rows[1:]] == ["needs a word"]
        assert log_markers.WORD_QUERY_NOTICE.format(notice="needs a word") in loguru_sink
        assert loguru_sink[-1] == log_markers.WORD_QUERY_RUN.format(text="tag:andes", count=0)

    def test_a_picked_suggestion_replaces_its_word_and_runs_again(
        self, screen: SearchScreen
    ) -> None:
        with patch.object(screen, "_run_word_query") as run:
            screen._on_suggestion_picked(Suggestion("scroge", "Scrooge"), "scroge -gold")
        assert screen.ids.word_search_input.text == "Scrooge -gold"
        run.assert_called_once_with("Scrooge -gold")

    def test_a_suggestion_keeps_its_query_when_the_picked_words_are_run_beside_it(
        self, screen: SearchScreen
    ) -> None:
        """The picked words' query replaces the one listed; the row still mends its own."""
        rows = self._run(
            screen,
            "scroge mcduck",
            WordQueryResult(suggestions=(Suggestion("scroge", "Scrooge"),)),
        )
        (suggestion_row,) = [r for r in rows if isinstance(r, _SuggestionButton)]
        screen._run_word_query('"duck" | "money"', list_words=False)  # ALL/ANY pressed

        with patch.object(screen, "_run_word_query") as run:
            suggestion_row.dispatch("on_release")

        assert screen.ids.word_search_input.text == "Scrooge mcduck"
        run.assert_called_once_with("Scrooge mcduck")

    def test_a_picked_suggestion_does_not_pick_the_spelling_on_the_way(
        self, screen: SearchScreen
    ) -> None:
        """The box's text lists the spelling alone; the query, not the word, is searched."""
        screen._search.get_words_matching.return_value = TermMatches(["scrooge"], 1)

        class _Box:
            """The box as kv binds it: its new text goes to the screen's handler."""

            def __setattr__(self, name: str, value: str) -> None:
                assert name == "text"
                screen.on_word_search_text(value)

        screen.ids.word_search_input = _Box()
        with (
            patch.object(screen, "_on_word_chip_selected") as picked,
            patch.object(screen, "_run_word_query") as run,
        ):
            screen._on_suggestion_picked(Suggestion("scroge", "Scrooge"), "scroge")
        picked.assert_not_called()
        run.assert_called_once_with("Scrooge")

    def test_the_speaker_filter_reruns_the_query(self, screen: SearchScreen) -> None:
        screen._word_query = "gold -mine"
        _offer_speakers(screen)
        with patch.object(screen, "_run_word_query") as run:
            _pick_speaker(screen, "Scrooge")
        run.assert_called_once_with("gold -mine", list_words=True, new_search=False)
        assert screen._said_by.speaker == "Scrooge"

    def test_the_bubbles_popup_highlights_the_query_terms(self, screen: SearchScreen) -> None:
        screen._word_query = "gold -mine"
        screen._word_query_result = WordQueryResult(highlight_terms=("gold", "gold's"))
        screen._speech_bubble_popup = MagicMock()
        screen._font_manager = MagicMock()
        with patch.object(search_screen, "show_speech_bubbles_popup") as show:
            screen._show_word_speech_bubbles("A Title", MagicMock())
        assert show.call_args.args[2] == "gold -mine"
        assert show.call_args.kwargs["highlight_terms"] == ("gold", "gold's")

    def test_a_literal_fallback_highlights_its_text_as_a_picked_word_does(
        self, screen: SearchScreen
    ) -> None:
        screen._word_query = "(gold"
        screen._word_query_result = WordQueryResult(used_literal_fallback=True)
        screen._speech_bubble_popup = MagicMock()
        screen._font_manager = MagicMock()
        with patch.object(search_screen, "show_speech_bubbles_popup") as show:
            screen._show_word_speech_bubbles("A Title", MagicMock())
        assert show.call_args.kwargs["highlight_terms"] is None

    def test_after_a_query_the_keyboard_goes_to_its_first_story(self, screen: SearchScreen) -> None:
        screen._word_search_results = [("Story A", "3", "Story A, 3 (2)", MagicMock())]
        with (
            patch.object(screen, "_blur_all_inputs"),
            patch.object(screen, "_draw_result_focus") as draw,
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
        ):
            screen._focus_after_query()
        assert screen._focus.area == "results"
        draw.assert_called_once_with()

    def test_with_no_story_it_goes_to_the_first_suggestion(self, screen: SearchScreen) -> None:
        query_row = _QueryRowButton(text="Search for:  scroge")
        suggestion = _SuggestionButton(Suggestion("scroge", "Scrooge"), text="Scrooge")
        with (
            patch.object(screen, "_get_word_chip_buttons", return_value=[query_row, suggestion]),
            patch.object(screen, "_blur_all_inputs"),
            patch.object(screen, "_draw_chip_focus") as draw,
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
        ):
            screen._focus_after_query()
        assert (screen._focus.area, screen._focus.chip_index) == ("tags", 1)
        draw.assert_called_once_with()

    def test_with_neither_it_goes_back_to_the_box(self, screen: SearchScreen) -> None:
        with (
            patch.object(screen, "_get_word_chip_buttons", return_value=[]),
            patch.object(screen, "_blur_all_inputs"),
            patch.object(screen, "_focus_active_input") as focus_box,
        ):
            screen._focus_after_query()
        assert screen._focus.area == "input"
        focus_box.assert_called_once_with()

    def test_in_the_tag_search_it_goes_where_a_tag_query_hands_it(
        self, screen: SearchScreen
    ) -> None:
        screen._active_mode = "Tag"
        with (
            patch.object(screen, "_blur_all_inputs"),
            patch.object(screen, "_focus_after_tag_query") as after_tags,
        ):
            screen._focus_after_query()
        after_tags.assert_called_once_with()

    def test_return_on_the_query_row_or_a_suggestion_runs_it_and_hands_on(
        self, screen: SearchScreen
    ) -> None:
        row = MagicMock(spec=_QueryRowButton)
        screen._focus.chip_index = 0
        with (
            patch.object(screen, "_clear_chip_focus"),
            patch.object(screen, "_focus_after_query") as focus,
        ):
            screen._handle_tags_enter([row])
        row.trigger_action.assert_called_once_with(duration=0)
        focus.assert_called_once_with()

    def test_left_from_the_results_lands_on_the_query_row(self, screen: SearchScreen) -> None:
        screen._word_query = "gold -mine"
        rows = [_QueryRowButton(text="Search for:  gold -mine"), _SearchResultButton(text="x")]
        with (
            patch.object(screen, "_get_word_chip_buttons", return_value=rows),
            patch.object(screen, "_draw_chip_focus"),
        ):
            screen._nav_back_to_chips()
        assert screen._focus.chip_index == 0

    def test_clear_forgets_the_query(self, screen: SearchScreen) -> None:
        screen._word_query, screen._box_query = "gold -mine", "gold -mine"
        screen.on_word_clear()
        assert (screen._word_query, screen._box_query, screen._word_query_result) == ("", "", None)


def _word_row(word: str, row_index: int = 0) -> _WordRow:
    return _WordRow(_SearchResultButton(text=word, row_index=row_index), _PlusButton(text="+"))


class TestWordBasket:
    """A word's + picks it to search with the others, ALL or ANY, from a row under the box."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="tags",
            _active_mode="Word",
            _search=MagicMock(),
            _selected_word="",
            _word_search_results=[],
            rows=[_word_row("gold", 0), _word_row("golden", 1)],
        ) as bare:
            bare._search.run_word_query.return_value = WordQueryResult(
                title_dict=_found(ENUM_TO_STR_TITLE[HELMET]),
                hit_counts={ENUM_TO_STR_TITLE[HELMET]: 1},
            )
            bare.ids.word_chips_layout.children = list(reversed(bare.rows))  # Kivy: last first
            yield bare

    @staticmethod
    def _basket_chips(screen: SearchScreen) -> list[MagicMock]:
        return cast("list[MagicMock]", screen._basket_row.chips)

    def test_a_words_plus_picks_it_and_runs_the_basket_beside_the_list(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(screen, "_list_query_words") as relist:
            screen._toggle_basket_word("gold")

        assert screen._word_basket.words == ["gold"]
        assert [(c.value, c.text) for c in self._basket_chips(screen)] == [
            ("", "ALL"),
            ("gold", "gold  \u00d7"),
        ]
        screen._search.run_word_query.assert_called_once_with(
            '"gold"', speaker=None, search_filter=None
        )
        relist.assert_not_called()  # the word list stays, to pick more from
        assert screen._basket_results
        assert screen.rows[0].plus_button.text == "\u2013"
        assert log_markers.WORD_BASKET_CHANGED.format(count=1, mode="ALL", words="gold") in (
            loguru_sink
        )
        assert loguru_sink[-1] == log_markers.WORD_QUERY_RUN.format(text='"gold"', count=1)

    def test_the_mode_chip_flips_all_and_any(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._toggle_basket_word("gold")
        screen._toggle_basket_word("golden")
        press(self._basket_chips(screen)[0])

        assert self._basket_chips(screen)[0].text == "ANY"
        assert log_markers.WORD_BASKET_MODE.format(mode="ANY") in loguru_sink
        assert screen._search.run_word_query.call_args.args[0] == '"gold" | "golden"'

    def test_a_words_chip_takes_it_out_and_an_empty_basket_empties_the_results(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("gold")
        press(self._basket_chips(screen)[1])

        assert screen._word_basket.words == []
        assert screen._basket_row.chips == []
        assert (screen._basket_results, screen._word_query) == (False, "")
        assert screen.rows[0].plus_button.text == "+"

    def test_the_plus_of_a_picked_word_puts_it_back(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen._toggle_basket_word("gold")
        assert screen._word_basket.words == []

    def test_an_emptied_basket_leaves_a_word_searched_alone_since(
        self, screen: SearchScreen
    ) -> None:
        """The stories listed are that word's, not the basket's: they stay, with its filters."""
        screen._toggle_basket_word("gold")
        screen._search.find_words.return_value = _found(ENUM_TO_STR_TITLE[HELMET])
        screen._on_word_chip_selected("golden")
        screen.ids.word_results_layout.clear_widgets.reset_mock()

        press(self._basket_chips(screen)[1])  # gold: taken out, the basket empty

        assert screen._word_basket.words == []
        assert screen._selected_word == "golden"
        assert [row.title_str for row in screen._word_search_results] == [ENUM_TO_STR_TITLE[HELMET]]
        screen.ids.word_results_layout.clear_widgets.assert_not_called()

    def test_typing_keeps_the_baskets_results(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen.ids.word_results_layout.clear_widgets.reset_mock()
        screen._search.get_words_matching.return_value = TermMatches(["mine"], 1)
        with patch.object(screen, "_on_word_chip_selected"):
            screen.on_word_search_text("min")
        screen.ids.word_results_layout.clear_widgets.assert_not_called()
        assert screen._word_query == '"gold"'

    def test_a_lone_match_typed_is_not_searched_over_the_baskets_results(
        self, screen: SearchScreen
    ) -> None:
        """Typed to be added to the picked words: their stories stay until it is pressed."""
        screen._toggle_basket_word("gold")
        screen._search.get_words_matching.return_value = TermMatches(["mine"], 1)

        screen.on_word_search_text("mine")

        screen._search.find_words.assert_not_called()
        assert (screen._basket_results, screen._word_query) == (True, '"gold"')
        assert screen._selected_word == ""

    def test_picking_a_word_alone_ends_the_baskets_results(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen._search.find_words.return_value = {}
        screen._on_word_chip_selected("golden")
        assert (screen._basket_results, screen._word_query) == (False, "")
        screen._search.find_words.assert_called_once_with("golden", speaker=None)
        assert screen._word_basket.words == ["gold"]  # still picked, for the next +

    def test_a_picked_word_s_row_is_marked_selected_and_the_last_one_unmarked(
        self, screen: SearchScreen
    ) -> None:
        # Marked by `selected`, which the kv rule paints: a colour set directly was
        # painted over when a mouse click's press state lapsed.
        screen._search.find_words.return_value = {}
        screen._on_word_chip_selected("gold")
        assert [r.word_button.selected for r in screen.rows] == [True, False]
        screen._on_word_chip_selected("golden")
        assert [r.word_button.selected for r in screen.rows] == [False, True]

    def test_the_speaker_filter_reruns_the_basket_beside_the_list(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("gold")
        _offer_speakers(screen)
        with patch.object(screen, "_run_word_query") as run:
            _pick_speaker(screen, "Donald")
        run.assert_called_once_with('"gold"', list_words=False, new_search=False)

    def test_clear_empties_the_basket(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen.on_word_clear()
        assert (screen._word_basket.words, screen._basket_row.chips) == ([], [])

    # --- keys ---

    def test_right_moves_to_the_plus_enter_picks_left_goes_back(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.list_part == "plus"
        assert 'Nav focus on _PlusButton "+".' in loguru_sink

        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert screen._word_basket.words == ["gold"]
        assert screen._focus.list_part == "plus"  # stays, to put it back or move on

        assert screen.handle_key(search_screen.KEY_LEFT) is True
        assert screen._focus.list_part == "word"

    def test_down_keeps_to_the_plus_column(self, screen: SearchScreen) -> None:
        screen.handle_key(search_screen.KEY_RIGHT)
        screen.handle_key(search_screen.KEY_DOWN)
        assert (screen._focus.chip_index, screen._focus.list_part) == (1, "plus")
        screen.handle_key(search_screen.KEY_ENTER)
        assert screen._word_basket.words == ["golden"]

    def test_right_from_the_plus_goes_on_to_the_era_row(self, screen: SearchScreen) -> None:
        screen.handle_key(search_screen.KEY_RIGHT)
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert (screen._focus.area, screen._focus.list_part) == ("era", "word")

    def test_up_from_the_first_word_is_the_basket_row_when_words_are_picked(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("golden")
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen._basket_row.focused) == ("basket", 0)

    def test_up_from_the_first_word_is_the_box_with_none_picked(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_focus_active_input"):
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"

    def test_down_from_the_box_is_the_basket_row_when_words_are_picked(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("gold")
        screen._focus.area = FocusArea.INPUT
        with patch.object(screen, "_blur_all_inputs"):
            assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert (screen._focus.area, screen._basket_row.focused) == ("basket", 0)

    def test_the_basket_rows_keys(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen._toggle_basket_word("golden")
        screen._nav_enter_basket()

        assert screen.handle_key(search_screen.KEY_ENTER) is True  # ALL -> ANY, and stays
        assert (screen._focus.area, screen._basket_row.focused) == ("basket", 0)
        assert screen._word_basket.combine.upper() == "ANY"

        screen.handle_key(search_screen.KEY_RIGHT)
        screen.handle_key(search_screen.KEY_RIGHT)
        assert screen.handle_key(search_screen.KEY_ENTER) is True  # golden comes out
        assert screen._word_basket.words == ["gold"]
        assert (screen._focus.area, screen._basket_row.focused) == ("basket", 1)

        assert screen.handle_key(search_screen.KEY_DOWN) is True  # to the word list
        assert (screen._focus.area, screen._focus.chip_index) == ("tags", 0)

        screen._nav_enter_basket()
        with patch.object(screen, "_focus_active_input"):
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"

    def test_taking_the_last_word_out_moves_the_keyboard_to_the_word_list(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("gold")
        screen._nav_enter_basket()
        screen.handle_key(search_screen.KEY_RIGHT)
        screen.handle_key(search_screen.KEY_ENTER)
        assert screen._word_basket.words == []
        assert (screen._focus.area, screen._focus.chip_index) == ("tags", 0)


def _tag(label: str, count: int = 3, *, exact: bool = False) -> TagMatch:
    return TagMatch(Tags.GYRO_GEARLOOSE, label, count, exact=exact)


class TestTagChips:
    """The chips keep the search's order, show each tag's count, and pick a whole name."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            _search=MagicMock(),
            _selected_tag="",
            _selected_member="",
            _current_tag=None,
            _tag_chip_counts={},
        ) as bare:
            yield bare

    def test_the_search_s_order_is_kept_not_resorted(self, screen: SearchScreen) -> None:
        screen._search.get_tags_matching.return_value = [_tag("Zebra"), _tag("Apple")]
        with patch.object(screen, "_rebuild_tag_chips"):
            screen.on_tag_search_text("ze")
        assert screen._tag_chip_strings == ["Zebra", "Apple"]

    @pytest.mark.parametrize(
        ("matches", "picked"),
        [
            ([_tag("Africa", exact=True), _tag("Central Africa")], "Africa"),  # whole name
            ([_tag("Duckburg")], "Duckburg"),  # the only one
            ([_tag("Daisy Duck"), _tag("Duckburg")], None),  # several, none whole
        ],
        ids=["exact", "alone", "neither"],
    )
    def test_a_whole_name_or_a_lone_tag_is_picked_as_typed(
        self, screen: SearchScreen, matches: list[TagMatch], picked: str | None
    ) -> None:
        screen._search.get_tags_matching.return_value = matches
        with (
            patch.object(screen, "_rebuild_tag_chips"),
            patch.object(screen, "_on_tag_result_selected") as select,
        ):
            screen.on_tag_search_text("text")
        if picked is None:
            select.assert_not_called()
        else:
            select.assert_called_once_with(picked)

    def test_typing_a_new_search_drops_the_tag_picked_before(self, screen: SearchScreen) -> None:
        """Its stories go as the box changes; left picked, Return picked no first tag."""
        screen._selected_tag = "Africa"
        screen._current_tag = TagGroups.AFRICA
        screen._search.get_tags_matching.return_value = [_tag("Daisy Duck"), _tag("Duckburg")]

        screen.on_tag_search_text("duck")

        assert (screen._selected_tag, screen._current_tag) == ("", None)

    def test_each_chip_shows_its_count_and_keeps_its_name(self, screen: SearchScreen) -> None:
        screen._tag_chip_counts = {"Africa": 17}
        stack = screen._make_main_chip_stack(["Africa"], selected="")
        [row] = stack.children
        assert isinstance(row, _TagRow)
        assert row.chip.text == "Africa"  # picked and logged by name
        assert row.chip.count_text == "17"
        assert row.plus_button.text == "+"

    def test_a_subgroup_member_is_marked_by_its_flag_not_its_name(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        """The arrow is drawn from `is_group`: the font has none, and the name stays the tag's."""
        screen._search.get_tag_group_members.return_value = [TagGroups.AFRICA, Tags.DUCKBURG]
        screen._search.get_tag_title_count.return_value = 7
        [stack] = screen._make_member_stacks(TagGroups.COUNTRIES)
        chips = [row.chip for row in reversed(stack.children)]
        assert [(c.text, c.is_group, c.is_open) for c in chips] == [
            ("Africa", True, False),
            ("Duckburg", False, False),
        ]

        with (
            patch.object(screen, "_show_tag_titles") as listed,
            patch.object(screen, "_rebuild_tag_chips"),
        ):
            chips[0].dispatch("on_release")
        listed.assert_called_once_with("Africa")
        assert log_markers.TAG_SELECTED_MEMBER.format(member="Africa") in loguru_sink

    @staticmethod
    def _chemistry(screen: SearchScreen) -> None:
        """List chemistry, a group whose members hold a subgroup, chemical names."""
        members = {
            TagGroups.CHEMISTRY: [Tags.DUCKMITE, TagGroups.CHEMICAL_NAMES, Tags.WEEMITE],
            TagGroups.CHEMICAL_NAMES: [Tags.GYRO_GEARLOOSE, Tags.DUCKBURG],
        }
        screen._search.get_tag_group_members.side_effect = lambda group: members[group]
        screen._search.get_tag_title_count.return_value = 3
        screen._search.resolve_tag.return_value = (TagGroups.CHEMISTRY, [])
        screen._tag_chip_strings = ["chemistry"]
        screen._tag_chip_groups = {"chemistry"}

    def test_a_group_left_out_of_a_new_search_opens_no_members(self, screen: SearchScreen) -> None:
        """Typing on with a group open: the new chips list without it, and nothing opens."""
        screen._selected_tag = "Africa"
        screen._current_tag = TagGroups.AFRICA
        screen._tag_chip_strings = ["Europe", "Asia"]
        with patch.object(screen, "_make_member_stacks") as members:
            screen._rebuild_tag_chips()
        members.assert_not_called()
        [stack] = [c.args[0] for c in screen.ids.tag_chips_layout.add_widget.call_args_list]
        assert [row.chip.text for row in reversed(stack.children)] == ["Europe", "Asia"]

    def test_a_subgroup_last_in_its_group_ends_the_stacks_with_its_members(
        self, screen: SearchScreen
    ) -> None:
        members = {
            TagGroups.CHEMISTRY: [Tags.DUCKMITE, TagGroups.CHEMICAL_NAMES],
            TagGroups.CHEMICAL_NAMES: [Tags.GYRO_GEARLOOSE, Tags.DUCKBURG],
        }
        screen._search.get_tag_group_members.side_effect = lambda group: members[group]
        screen._search.get_tag_title_count.return_value = 3
        screen._open_subgroup = TagGroups.CHEMICAL_NAMES

        stacks = screen._make_member_stacks(TagGroups.CHEMISTRY)

        texts = [[row.chip.text for row in reversed(st.children)] for st in stacks]
        assert texts == [["duckmite", "chemical names"], ["Gyro Gearloose", "Duckburg"]]

    def test_a_chip_given_its_colour_keeps_it(self) -> None:
        chip = search_screen._TagChipButton(text="Africa", chip_bg_color=(0.1, 0.2, 0.3, 1))
        assert tuple(chip.chip_bg_color) == pytest.approx((0.1, 0.2, 0.3, 1))

    def test_a_picked_group_pressed_again_closes_then_opens(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        self._chemistry(screen)
        with (
            patch.object(screen, "_rebuild_tag_chips"),
            patch.object(screen, "_show_tag_titles") as listed,
        ):
            screen._on_tag_chip_pressed("chemistry")
            assert screen._current_tag is TagGroups.CHEMISTRY  # open: its members listed
            screen._on_tag_chip_pressed("chemistry")
            assert screen._current_tag is None  # closed
            assert screen._selected_tag == "chemistry"  # still picked: its stories listed
            screen._on_tag_chip_pressed("chemistry")
            assert screen._current_tag is TagGroups.CHEMISTRY  # open again
        assert [c.args[0] for c in listed.call_args_list] == ["chemistry"] * 3
        assert log_markers.TAG_GROUP_CLOSED.format(group="chemistry") in loguru_sink

    def test_a_plain_tag_pressed_again_stays_picked(self, screen: SearchScreen) -> None:
        screen._search.resolve_tag.return_value = (Tags.DUCKBURG, [])
        screen._tag_chip_strings = ["Duckburg"]
        with patch.object(screen, "_rebuild_tag_chips"), patch.object(screen, "_show_tag_titles"):
            screen._on_tag_chip_pressed("Duckburg")
            screen._on_tag_chip_pressed("Duckburg")
        assert (screen._selected_tag, screen._current_tag) == ("Duckburg", Tags.DUCKBURG)

    def test_the_open_group_s_chip_points_down(self, screen: SearchScreen) -> None:
        self._chemistry(screen)
        screen._current_tag = TagGroups.CHEMISTRY
        stack = screen._make_main_chip_stack(["chemistry"], selected="chemistry")
        [row] = stack.children
        assert (row.chip.is_group, row.chip.is_open) == (True, True)

    def test_an_open_subgroup_s_members_follow_its_chip_a_level_in(
        self, screen: SearchScreen
    ) -> None:
        self._chemistry(screen)
        screen._open_subgroup = TagGroups.CHEMICAL_NAMES
        stacks = screen._make_member_stacks(TagGroups.CHEMISTRY)
        texts = [[row.chip.text for row in reversed(st.children)] for st in stacks]
        assert texts == [
            ["duckmite", "chemical names"],
            ["Gyro Gearloose", "Duckburg"],  # chemical names', a level in
            ["weemite"],
        ]
        assert [st.padding[0] for st in stacks] == [dp(24), dp(38), dp(24)]
        assert all(st.is_member_layout for st in stacks)  # all walked as members
        [_, subgroup] = [row.chip for row in reversed(stacks[0].children)]
        assert (subgroup.is_group, subgroup.is_open) == (True, True)

    def test_a_subgroup_member_opens_then_closes(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        self._chemistry(screen)
        with (
            patch.object(screen, "_rebuild_tag_chips") as rebuilt,
            patch.object(screen, "_show_tag_titles") as listed,
        ):
            screen._on_member_chip_pressed(TagGroups.CHEMICAL_NAMES)
            assert screen._open_subgroup is TagGroups.CHEMICAL_NAMES
            screen._on_member_chip_pressed(TagGroups.CHEMICAL_NAMES)
            assert screen._open_subgroup is None
        assert rebuilt.call_count == 2  # noqa: PLR2004
        assert [c.args[0] for c in listed.call_args_list] == ["chemical names"] * 2
        assert screen._selected_member == "chemical names"  # still picked: its stories listed
        assert log_markers.TAG_GROUP_OPENED.format(group="chemical names") in loguru_sink
        assert log_markers.TAG_GROUP_CLOSED.format(group="chemical names") in loguru_sink

    def test_picking_another_tag_closes_the_open_subgroup(self, screen: SearchScreen) -> None:
        self._chemistry(screen)
        screen._open_subgroup = TagGroups.CHEMICAL_NAMES
        with patch.object(screen, "_rebuild_tag_chips"), patch.object(screen, "_show_tag_titles"):
            screen._on_tag_result_selected("chemistry")
        assert screen._open_subgroup is None

    def test_listing_a_tag_s_stories_is_logged_with_their_count(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search.resolve_tag.return_value = (Tags.GYRO_GEARLOOSE, [PIRATE_GOLD, HELMET])
        screen._search.get_title_display_strings.return_value = ["T1", "T2"]
        with (
            patch.object(screen, "_populate_title_results"),
            patch.object(screen, "_update_background_from_results"),
        ):
            screen._show_tag_titles("Gyro Gearloose")
        assert 'Tag search: "Gyro Gearloose" lists 2 stories.' in loguru_sink

    def test_a_listed_story_is_gone_to_with_the_tag_that_listed_it(
        self, screen: SearchScreen
    ) -> None:
        screen._listed_tag = "first Daisy appearance"
        screen._search.resolve_tag.return_value = (Tags.FIRST_DAISY, [])
        screen.on_goto_title = MagicMock()
        screen._on_tag_result_goto_title("The Mighty Trapper")
        screen._search.resolve_tag.assert_called_once_with("first daisy appearance")
        screen.on_goto_title.assert_called_once_with("The Mighty Trapper", [Tags.FIRST_DAISY])

    def test_a_group_s_listed_story_is_gone_to_with_no_tag(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Africa"
        screen._search.resolve_tag.return_value = (TagGroups.AFRICA, [])
        screen.on_goto_title = MagicMock()
        screen._on_tag_result_goto_title("Story 1")
        screen.on_goto_title.assert_called_once_with("Story 1", [])


def _tag_stack(*labels: str) -> MagicMock:
    """Return a stand-in tag list stack of a real row per label, as a main chip stack holds."""
    stack = MagicMock()
    rows = [
        _TagRow(search_screen._TagChipButton(text=label), _PlusButton(text="+")) for label in labels
    ]
    stack.children = list(reversed(rows))  # Kivy: last first
    stack.is_member_layout = False
    return stack


class TestTagBasket:
    """A tag's + picks it; the picked-tags row flips ALL/ANY and steps a tag to left out."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="tags",
            _active_mode="Tag",
            _search=MagicMock(),
            _tag_titles=[],
            on_search_results_title_changed=None,
            _selected_tag="",
            _selected_member="",
            _current_tag=None,
            _tag_chip_strings=[],
            _tag_chip_counts={},
            stack=_tag_stack("Scrooge", "Gyro"),
        ) as bare:
            bare._search.titles_for_tag_selection.return_value = [PIRATE_GOLD, HELMET]
            bare._search.get_title_display_strings.return_value = ["Story 1", "Story 2"]
            bare._search.resolve_tag.side_effect = lambda name: (
                SimpleNamespace(value=name.title()),
                [],
            )
            bare.ids.tag_chips_layout.children = [bare.stack]
            yield bare

    @staticmethod
    def _basket_chips(screen: SearchScreen) -> list[MagicMock]:
        return cast("list[MagicMock]", screen._tag_basket_row.chips)

    def test_a_tags_plus_picks_it_and_lists_the_combined_stories(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(screen, "_populate_title_results") as populate:
            screen._toggle_tag_basket("Scrooge")

        assert [(c.value, c.text) for c in self._basket_chips(screen)] == [
            ("", "ALL"),
            ("Scrooge", "Scrooge"),
        ]
        screen._search.titles_for_tag_selection.assert_called_once_with(TagSelection(("Scrooge",)))
        assert populate.call_args.args[1] == ["Story 1", "Story 2"]
        assert screen._tag_basket_results
        assert log_markers.TAG_BASKET_CHANGED.format(count=1, mode="ALL", tags="Scrooge") in (
            loguru_sink
        )
        assert loguru_sink[-1] == log_markers.TAG_COMBINED_RESULTS.format(tags="Scrooge", count=2)

    def test_a_combined_story_is_gone_to_with_the_included_tags(self, screen: SearchScreen) -> None:
        items = {
            "daisy": Tags.DAISY,
            "gyro": Tags.GYRO_GEARLOOSE,
            "scrooge": Tags.FIRST_UNCLE_SCROOGE,
        }
        screen._search.resolve_tag.side_effect = lambda name: (items[name], [])
        screen.on_goto_title = MagicMock()
        with patch.object(screen, "_populate_title_results"):
            for name in ("Gyro", "Daisy", "Scrooge"):
                screen._toggle_tag_basket(name)
            press(self._basket_chips(screen)[3])  # Scrooge: left out
        screen._on_tag_result_goto_title("Story 1")
        screen.on_goto_title.assert_called_once_with("Story 1", [Tags.GYRO_GEARLOOSE, Tags.DAISY])

    def test_an_emptied_basket_leaves_a_tag_listed_alone_since(self, screen: SearchScreen) -> None:
        """The stories listed are that tag's, not the picked tags': they stay."""
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Scrooge")
            screen._on_tag_result_selected("Gyro")
            screen.ids.tag_title_results_layout.clear_widgets.reset_mock()

            screen._toggle_tag_basket("Scrooge")  # put back: none picked now

        assert len(screen._tag_basket) == 0
        assert (screen._selected_tag, screen._listed_tag) == ("Gyro", "Gyro")
        screen.ids.tag_title_results_layout.clear_widgets.assert_not_called()

    def test_a_picked_tags_chip_steps_it_to_left_out_then_back(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Scrooge")
            screen._toggle_tag_basket("Gyro")
            press(self._basket_chips(screen)[2])  # Gyro: left out
            assert self._basket_chips(screen)[2].text == "not Gyro"
            selection = screen._search.titles_for_tag_selection.call_args.args[0]
            assert selection == TagSelection(("Scrooge",), ("Gyro",))
            press(self._basket_chips(screen)[2])  # and put back
        assert [c.value for c in self._basket_chips(screen)] == ["", "Scrooge"]

    def test_the_mode_chip_flips_all_and_any(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Scrooge")
            screen._toggle_tag_basket("Gyro")
            press(self._basket_chips(screen)[0])
        assert self._basket_chips(screen)[0].text == "ANY"
        assert log_markers.TAG_BASKET_MODE.format(mode="ANY") in loguru_sink
        assert screen._search.titles_for_tag_selection.call_args.args[0].combine.upper() == "ANY"

    def test_only_left_out_tags_list_nothing_and_say_why(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
            press(self._basket_chips(screen)[1])
        added = [c.args[0] for c in screen.ids.tag_title_results_layout.add_widget.call_args_list]
        assert added[-1].text == "Include a tag to list stories"

    def test_the_plus_shows_what_is_picked(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
        rows = list(reversed(screen.stack.children))
        assert [r.plus_button.text for r in rows] == ["+", "\u2013"]

    def test_emptying_the_basket_empties_the_results(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
            screen._toggle_tag_basket("Gyro")
        assert (screen._tag_basket_results, screen._tag_titles) == (False, [])

    def test_typing_keeps_the_combined_stories(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
        screen.ids.tag_title_results_layout.clear_widgets.reset_mock()
        screen._search.get_tags_matching.return_value = []
        screen.on_tag_search_text("sc")
        screen.ids.tag_title_results_layout.clear_widgets.assert_not_called()

    def test_picking_one_tag_alone_ends_the_combined_stories(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
        with patch.object(screen, "_rebuild_tag_chips"), patch.object(screen, "_show_tag_titles"):
            screen._on_tag_result_selected("Scrooge")
        assert not screen._tag_basket_results

    def test_clear_empties_the_picked_tags(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
        screen.on_tag_clear()
        assert (screen._tag_basket.tags, screen._tag_basket_row.chips) == ({}, [])

    # --- typed tags ---

    def test_typed_tags_are_offered_as_one_chip_and_logged_per_keystroke(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen.on_tag_search_text("scrooge + gy")
        assert screen._tag_box_query == "scrooge + gy"
        assert log_markers.SEARCH_TAG_RESULTS.format(count=0, text="scrooge + gy") in loguru_sink
        (stack,) = [c.args[0] for c in screen.ids.tag_chips_layout.add_widget.call_args_list]
        (chip,) = stack.children
        assert isinstance(chip, _TagQueryChip)
        assert chip.text == "Combine:  scrooge + gy"
        screen._search.get_tags_matching.assert_not_called()

    def test_return_combines_the_typed_tags_in_place_of_the_picked(
        self, screen: SearchScreen
    ) -> None:
        screen._search.parse_tag_query.return_value = ParsedTagQuery(
            TagSelection(("scrooge",), ("gyro",))
        )
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Donald")
            screen._tag_box_query = "scrooge -gyro"
            with patch.object(screen, "_focus_after_query") as focus:
                screen.on_search_input_enter()
        assert [(c.value, c.text) for c in self._basket_chips(screen)] == [
            ("", "ALL"),
            ("Scrooge", "Scrooge"),
            ("Gyro", "not Gyro"),
        ]
        focus.assert_called_once_with()

    def test_typed_tags_that_cannot_combine_say_why_under_their_chip(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search.parse_tag_query.return_value = ParsedTagQuery(error="Use + or |")
        assert screen._run_tag_query("a + b | c") is False
        assert log_markers.TAG_QUERY_NOTICE.format(notice="Use + or |") in loguru_sink
        (stack,) = [c.args[0] for c in screen.ids.tag_chips_layout.add_widget.call_args_list]
        chip, notice = reversed(stack.children)
        assert (type(chip), notice.text) == (_TagQueryChip, "Use + or |")
        assert not screen._tag_basket

    def test_a_typed_year_range_is_a_chip_that_enter_takes_out(self, screen: SearchScreen) -> None:
        screen._search.parse_tag_query.return_value = ParsedTagQuery(
            TagSelection(("gyro",), years=(1950, 1955), volumes=(5, 8))
        )
        with patch.object(screen, "_populate_title_results"):
            screen._run_tag_query("gyro year:1950-55 vol:5-8")
            assert [(c.value, c.text) for c in self._basket_chips(screen)] == [
                ("", "ALL"),
                ("Gyro", "Gyro"),
                ("year:", "years 1950-55"),
                ("vol:", "vols 5-8"),
            ]
            selection = screen._search.titles_for_tag_selection.call_args.args[0]
            assert (selection.years, selection.volumes) == ((1950, 1955), (5, 8))
            press(self._basket_chips(screen)[2])  # the years: out, not stepped on
        assert [c.value for c in self._basket_chips(screen)] == ["", "Gyro", "vol:"]
        selection = screen._search.titles_for_tag_selection.call_args.args[0]
        assert (selection.years, selection.volumes) == (None, (5, 8))

    # --- keys ---

    def test_right_moves_to_the_tags_plus_enter_picks_left_goes_back(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.list_part == "plus"
        assert 'Nav focus on _PlusButton "+".' in loguru_sink
        with patch.object(screen, "_populate_title_results"):
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert list(screen._tag_basket.tags) == ["Scrooge"]
        assert screen.handle_key(search_screen.KEY_LEFT) is True
        assert screen._focus.list_part == "word"
        assert 'Nav focus on _TagChipButton "Scrooge".' in loguru_sink

    def test_up_from_the_first_tag_is_the_picked_tags_row(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_populate_title_results"):
            screen._toggle_tag_basket("Gyro")
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen._tag_basket_row.focused) == ("basket", 0)
        with patch.object(screen, "_populate_title_results"):
            assert screen.handle_key(search_screen.KEY_ENTER) is True  # ALL -> ANY, stays
        assert (screen._focus.area, screen._tag_basket_row.focused) == ("basket", 0)
        assert screen.handle_key(search_screen.KEY_DOWN) is True  # back to the tag list
        assert screen._focus.area == "tags"


class TestSearchInputEnter:
    """Enter in a search input focuses the first title-result row (any mode)."""

    @staticmethod
    def _enter_ready_screen(mode: str) -> SearchScreen:
        screen = _make_bare_screen()
        screen._active_mode = mode
        screen._focus.active = True
        screen.on_request_nav_focus = None
        screen._focus.area = FocusArea.INPUT
        screen._focus.result_index = 3
        screen._focus.row_part = RowPart.SPEECH
        return screen

    def test_enter_with_rows_focuses_first_row(self) -> None:
        screen = self._enter_ready_screen("Title")

        with (
            patch.object(SearchScreen, "_get_active_result_rows", return_value=[_fake_row(0)]),
            patch.object(SearchScreen, "_blur_all_inputs") as blur,
            patch.object(SearchScreen, "_draw_result_focus") as draw,
        ):
            screen.on_search_input_enter()

        assert screen._focus.area == "results"
        assert screen._focus.result_index == 0
        assert screen._focus.row_part == "title"
        blur.assert_called_once()
        draw.assert_called_once()

    def test_enter_with_chips_auto_picks_first_chip_and_stays_on_chips(self) -> None:
        screen = self._enter_ready_screen("Tag")
        screen._selected_tag = ""
        screen._selected_member = ""
        screen._focus.chip_index = 5
        chip = MagicMock()
        chip.text = "Duckburg"
        chip.trigger_action.side_effect = (
            lambda duration: setattr(screen, "_selected_tag", "Duckburg")  # noqa: ARG005
        )

        with (
            patch.object(SearchScreen, "_get_active_chip_buttons", return_value=[chip]),
            patch.object(SearchScreen, "_blur_all_inputs") as blur,
            patch.object(SearchScreen, "_draw_chip_focus") as draw,
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
        ):
            screen.on_search_input_enter()

        chip.trigger_action.assert_called_once_with(duration=0)
        assert screen._focus.area == "tags"
        assert screen._focus.chip_index == 0
        blur.assert_called_once()
        draw.assert_called_once()

    def test_enter_with_selected_chip_focuses_it_without_picking_again(self) -> None:
        screen = self._enter_ready_screen("Word")
        screen._selected_word = "squash"
        chips = [MagicMock(), MagicMock()]
        chips[0].text = "squab"
        chips[1].text = "squash"

        with (
            patch.object(SearchScreen, "_get_active_chip_buttons", return_value=chips),
            patch.object(SearchScreen, "_blur_all_inputs"),
            patch.object(SearchScreen, "_draw_chip_focus") as draw,
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
        ):
            screen.on_search_input_enter()

        for chip in chips:
            chip.trigger_action.assert_not_called()
        assert screen._focus.area == "tags"
        assert screen._focus.chip_index == 1
        draw.assert_called_once()

    def test_enter_with_no_rows_and_no_chips_is_a_no_op(self) -> None:
        screen = self._enter_ready_screen("Word")

        with (
            patch.object(SearchScreen, "_get_active_result_rows", return_value=[]),
            patch.object(SearchScreen, "_get_active_chip_buttons", return_value=[]),
            patch.object(SearchScreen, "_blur_all_inputs") as blur,
            patch.object(SearchScreen, "_draw_result_focus") as draw,
        ):
            screen.on_search_input_enter()

        assert screen._focus.area == "input"
        blur.assert_not_called()
        draw.assert_not_called()

    def test_enter_with_nav_inactive_requests_nav_focus(self) -> None:
        screen = self._enter_ready_screen("Title")
        screen._focus.active = False
        exit_cb = MagicMock()
        screen.on_request_nav_focus = MagicMock(side_effect=lambda: screen.adopt_nav_focus(exit_cb))

        with (
            patch.object(SearchScreen, "_get_active_result_rows", return_value=[_fake_row(0)]),
            patch.object(SearchScreen, "_blur_all_inputs"),
            patch.object(SearchScreen, "_draw_result_focus"),
        ):
            screen.on_search_input_enter()

        screen.on_request_nav_focus.assert_called_once_with()
        assert screen._focus.active is True
        assert screen._nav_on_exit_request is exit_cb
        assert screen._focus.area == "results"


class TestAdoptNavFocus:
    """adopt_nav_focus activates nav without stomping the screen's focus state."""

    def test_sets_active_and_exit_request_only(self, loguru_sink: list[str]) -> None:
        screen = _make_bare_screen()
        screen._focus.active = False
        screen._nav_on_exit_request = None
        screen._focus.area = FocusArea.RESULTS
        exit_cb = MagicMock()

        screen.adopt_nav_focus(exit_cb)

        assert screen._focus.active is True
        assert screen._nav_on_exit_request is exit_cb
        assert screen._focus.area == "results"
        assert loguru_sink[-1] == log_markers.SEARCH_ADOPTED_NAV


class TestSearchMarkers:
    """Result counts and clears are logged, so a no-match search is observable."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen() as bare:
            yield bare

    def test_title_results_are_counted(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        screen._search = MagicMock()
        screen._search.search.return_value = SimpleNamespace(
            titles=[], title_strings=["Vacation Time", "Vacation Misery"]
        )
        with (
            patch.object(screen, "_populate_title_results"),
            patch.object(screen, "_update_background_from_results"),
        ):
            screen.on_title_search_text("vac")
        assert "Search results: 2 titles for 'vac'." in loguru_sink

    def test_word_results_are_counted(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        screen._word_search_results = []
        screen._populate_word_results_layout(MagicMock())
        assert "Search results: 0 word rows." in loguru_sink

    def test_tag_results_are_counted_per_keystroke(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search = MagicMock()
        screen._search.get_tags_matching.return_value = [
            TagMatch(Tags.SCROOGE_NOT_IN_US, "Scrooge", 5),
            TagMatch(Tags.GYRO_GEARLOOSE, "Scrooge's", 2),
        ]
        with (
            patch.object(screen, "_clear_tag_title_results"),
            patch.object(screen, "_rebuild_tag_chips"),
        ):
            screen.on_tag_search_text("sc")
        assert "Search results: 2 tags for 'sc'." in loguru_sink

    def test_a_single_character_tag_query_logs_nothing(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(screen, "_clear_tag_title_results"):
            screen.on_tag_search_text("s")
        assert not [line for line in loguru_sink if line.startswith("Search results")]

    def test_word_matches_are_counted_per_keystroke(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search = MagicMock()
        screen._search.get_words_matching.return_value = TermMatches([], 0)
        screen.on_word_search_text("air")
        assert 'Word search: "air" matched 0 words.' in loguru_sink

    def test_each_clear_button_logs(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        screen._tag_chip_strings = ["x"]
        screen._selected_member = "y"
        screen._clear_tag_title_results = MagicMock()
        screen.on_all_clear()
        screen.on_title_clear()
        screen.on_tag_clear()
        screen.on_word_clear()
        for kind in ("all", "title", "tag", "word"):
            assert f"Search cleared: {kind}." in loguru_sink

    def test_the_all_clear_empties_its_box_and_gives_it_the_keys(
        self, screen: SearchScreen
    ) -> None:
        screen.ids.all_search_input.text = "gyro"
        screen.ids.all_search_input.focus = False
        screen.on_all_clear()
        assert screen.ids.all_search_input.text == ""
        assert screen.ids.all_search_input.focus is True

    def test_a_clear_for_the_bar_s_search_leaves_the_keys_where_they_are(
        self, screen: SearchScreen
    ) -> None:
        """The bar hands them to the box itself, a frame later, by the remote's focus."""
        screen.ids.all_search_input.text = "gyro"
        screen.ids.all_search_input.focus = False
        screen.on_all_clear(take_keys=False)
        assert screen.ids.all_search_input.text == ""
        assert screen.ids.all_search_input.focus is False


class TestAllMode:
    """The All list is the panel's: the screen types into it, and walks its rows."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(_active_mode=SearchScreenMode.ALL, _all_panel=MagicMock()) as bare:
            yield bare

    def test_the_box_s_text_is_listed_by_the_panel(self, screen: SearchScreen) -> None:
        screen.on_all_search_text("gyro")
        screen._all_panel.show.assert_called_once_with("gyro")

    def test_the_keys_walk_the_panel_s_rows(self, screen: SearchScreen) -> None:
        rows = [Button(text="The Golden Helmet"), Button(text="gyro")]
        screen._all_panel.rows.return_value = rows
        assert screen._get_active_result_rows() == rows

    def test_a_new_list_forgets_the_row_marked_opened_and_rotates_its_stories(
        self, screen: SearchScreen
    ) -> None:
        old_row = MagicMock()
        screen._selected_result_buttons = {
            SearchScreenMode.ALL: old_row,
            SearchScreenMode.TITLE: MagicMock(),
        }
        with patch.object(screen, "_update_background_from_results") as background:
            screen._on_all_listed([Titles.GOLDEN_HELMET_THE])
        assert SearchScreenMode.ALL not in screen._selected_result_buttons
        assert SearchScreenMode.TITLE in screen._selected_result_buttons
        background.assert_called_once_with(SearchScreenMode.ALL, [Titles.GOLDEN_HELMET_THE])

    def test_go_back_to_all_puts_the_keys_on_the_row_all_last_pressed(
        self, screen: SearchScreen
    ) -> None:
        """Not the row another search pressed since: All keeps its own."""
        rows = [Button(text="The Golden Helmet"), Button(text="gyro")]
        screen._all_panel.rows.return_value = rows
        screen._all_panel.last_pressed = rows[1]
        screen._last_activated_result = Button(text="a Tags story")
        screen._last_activated_word_sub_focus = RowPart.SPEECH
        with patch.object(screen, "_once_the_list_settles"):
            screen.enter_nav_focus_at_last_result(MagicMock())
        assert screen._focus.area == FocusArea.RESULTS
        assert screen._focus.result_index == 1
        assert screen._focus.row_part == RowPart.TITLE

    def test_the_row_s_ring_is_drawn_once_the_list_has_settled(self, screen: SearchScreen) -> None:
        rows = [Button(text="The Golden Helmet")]
        screen._all_panel.rows.return_value = rows
        screen._all_panel.last_pressed = rows[0]
        with (
            patch.object(screen, "_once_the_list_settles", side_effect=lambda settled: settled()),
            patch.object(screen, "_draw_result_focus") as draw,
        ):
            screen.enter_nav_focus_at_last_result(MagicMock())
        draw.assert_called_once_with()

    @pytest.mark.parametrize("left_by", ["leaving the screen", "moving to the box"])
    def test_no_ring_is_drawn_on_a_row_the_keys_left_before_the_list_settled(
        self, screen: SearchScreen, left_by: str
    ) -> None:
        """A wiki's "Goto Title" gives the keys back to its All row, then to the title view."""
        rows = [Button(text="The Golden Helmet")]
        screen._all_panel.rows.return_value = rows
        screen._all_panel.last_pressed = rows[0]
        settled: list[Callable[[], None]] = []
        with (
            patch.object(screen, "_once_the_list_settles", side_effect=settled.append),
            patch.object(screen, "_draw_result_focus") as draw,
        ):
            screen.enter_nav_focus_at_last_result(MagicMock())
            if left_by == "leaving the screen":
                screen._focus.active = False
            else:
                screen._focus.area = FocusArea.INPUT
            settled[0]()
        draw.assert_not_called()

    def test_the_screen_says_whether_the_keys_are_on_it(self, screen: SearchScreen) -> None:
        screen._focus.active = False
        assert not screen.is_nav_active
        screen._focus.active = True
        assert screen.is_nav_active


class TestAllWiki:
    """All's wiki section: its index built when All is first shown, its rows opening the wiki."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(_active_mode=SearchScreenMode.ALL, _all_panel=MagicMock()) as bare:
            bare.on_open_wiki = MagicMock()
            yield bare

    def test_showing_all_starts_the_wiki_index(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_rotate_background"):
            screen.set_mode(SearchScreenMode.TITLE)
            screen._all_panel.warm_wiki.assert_not_called()
            screen.set_mode(SearchScreenMode.ALL)
        screen._all_panel.warm_wiki.assert_called_once_with()

    @pytest.mark.parametrize(
        ("page", "text"), [(Path("/wiki/gyro.md"), None), (None, "gyro")], ids=["page", "search"]
    )
    def test_a_wiki_row_opens_the_wiki(
        self, screen: SearchScreen, page: Path | None, text: str | None
    ) -> None:
        screen._open_wiki(page, text)
        screen.on_open_wiki.assert_called_once_with(page, text)

    @pytest.mark.parametrize("by_key", [True, False])
    def test_a_clicked_wiki_row_gives_up_the_keys_before_the_wiki_opens(
        self, screen: SearchScreen, by_key: bool
    ) -> None:
        """Its close puts them back where they were at the opening: a ring, for a click."""
        done: list[str] = []
        screen.on_open_wiki = lambda _page, text: done.append(f"wiki: {text}")
        screen.on_clicked_away = lambda: done.append("keys given up")
        screen._pressing_row_by_key = by_key
        screen._open_wiki(None, "gyro")
        assert done == (["wiki: gyro"] if by_key else ["keys given up", "wiki: gyro"])

    def test_with_no_wiki_to_open_a_wiki_row_does_nothing(self, screen: SearchScreen) -> None:
        """A screen not yet wired to the main screen: nothing opens, and nothing is raised."""
        screen.on_open_wiki = None
        screen._open_wiki(Path("/wiki/gyro.md"), None)


class TestTheAllPanelIsWiredToTheScreen:
    """Each kind of All row does what the screen's own rows do: the panel is told how."""

    HELMET = TitleRow(Titles.GOLDEN_HELMET_THE, "The Golden Helmet")
    GYRO_PAGE = SearchHit(Path("/wiki/gyro.md"), "Gyro Gearloose", "Characters", "title", 1)
    GYRO_TAG = TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 47, exact=True))
    FOUND = AllSearchResult(
        "gyro",
        (
            Section(SectionKind.TITLES, (HELMET,), 1),
            Section(SectionKind.TAGS, (GYRO_TAG,), 1),
            Section(
                SectionKind.WIKI,
                (WikiRow(GYRO_PAGE, "Gyro Gearloose"), MoreRow(SectionKind.WIKI, "gyro")),
                9,
            ),
        ),
        WikiState.READY,
    )

    def test_every_row_reaches_the_screen_s_own_handler(self) -> None:
        with _bare_screen(_active_mode=SearchScreenMode.ALL, _search=MagicMock()) as screen:
            wiki_search = MagicMock()
            with (
                patch.object(screen, "_on_result_goto_title") as goto_title,
                patch.object(screen, "_open_wiki") as open_wiki,
                patch.object(screen, "_hand_off") as hand_off,
                patch.object(screen, "_mark_result_selected") as marked,
                patch.object(screen, "_on_all_listed") as listed,
                patch.object(search_screen, "AllSearch") as all_search,
            ):
                all_search.return_value.search.return_value = self.FOUND
                panel = screen._make_all_panel(BoxLayout(orientation="vertical"), wiki_search)
                panel.show("gyro")
                rows = panel.rows()
                for row in rows:
                    row.dispatch("on_release")
        all_search.assert_called_once_with(screen._search, wiki_search)
        listed.assert_called_once_with([Titles.GOLDEN_HELMET_THE])
        assert [call.args for call in marked.call_args_list] == [(row,) for row in rows]
        goto_title.assert_called_once_with("The Golden Helmet")
        hand_off.assert_called_once_with(HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True))
        assert [call.args for call in open_wiki.call_args_list] == [
            (self.GYRO_PAGE.path, None),
            (None, "gyro"),
        ]


class TestHandOff:
    """An All row sends the user on: the tree shows the search, which then takes the text."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            _active_mode=SearchScreenMode.ALL,
            _selected_tag="",
            _selected_member="",
            _selected_word="",
            _word_query="",
            on_request_nav_focus=None,
            _all_panel=MagicMock(),
        ) as bare:
            bare.on_hand_off = MagicMock()
            bare._all_panel.rows.return_value = []
            with patch.object(bare, "_blur_all_inputs"):
                yield bare

    @pytest.fixture
    def box(self, screen: SearchScreen) -> Iterator[MagicMock]:
        box = MagicMock()
        with patch.object(screen, "_active_input", return_value=box):
            yield box

    def test_the_tree_is_asked_first_and_the_box_waits_for_its_mode(
        self, screen: SearchScreen, box: MagicMock
    ) -> None:
        hand_off = HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True)
        screen._hand_off(hand_off)
        screen.on_hand_off.assert_called_once_with(SearchScreenMode.TAG)
        assert screen._pending_hand_off is hand_off
        assert box.text != "Gyro Gearloose"

    def test_the_ring_on_the_row_pressed_is_cleared_before_the_tree_changes_the_mode(
        self, screen: SearchScreen
    ) -> None:
        """Cleared after, it would be looked for among the rows of the search handed to."""
        rows = [Button(text="The Golden Helmet"), Button(text="Gyro Gearloose")]
        screen._all_panel.rows.return_value = rows
        order = MagicMock()
        order.attach_mock(screen.on_hand_off, "tree")
        with patch.object(search_screen, "clear_focus_in_list") as clear:
            order.attach_mock(clear, "clear")
            screen._hand_off(HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True))
        assert order.mock_calls == [
            ("clear", (rows, search_screen._SEARCH_NAV_FOCUS_GROUP), {}),
            ("tree", (SearchScreenMode.TAG,), {}),
        ]

    def test_the_mode_it_waits_for_takes_it_once(self, screen: SearchScreen) -> None:
        hand_off = HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True)
        screen._pending_hand_off = hand_off
        with (
            patch.object(screen, "_rotate_background"),
            patch.object(screen, "_show_handed_off") as shown,
        ):
            screen.set_mode(SearchScreenMode.WORD)
            shown.assert_not_called()
            screen.set_mode(SearchScreenMode.TAG)
            screen.set_mode(SearchScreenMode.TAG)
        shown.assert_called_once_with(hand_off)
        assert screen._pending_hand_off is None

    def test_a_tag_is_put_in_the_box_then_picked_and_its_stories_get_the_keys(
        self, screen: SearchScreen, box: MagicMock, loguru_sink: list[str]
    ) -> None:
        screen._active_mode = SearchScreenMode.TAG
        with (
            patch.object(screen, "_on_tag_result_selected") as picked,
            patch.object(screen, "_get_active_result_rows", return_value=[Button()]),
            patch.object(screen, "_nav_to_results") as to_results,
        ):
            screen._show_handed_off(HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True))
        assert box.text == "Gyro Gearloose"
        picked.assert_called_once_with("Gyro Gearloose")
        to_results.assert_called_once_with(once_settled=True)
        assert (
            log_markers.ALL_SEARCH_HANDED_OFF.format(
                text="Gyro Gearloose", mode=SearchScreenMode.TAG
            )
            in loguru_sink
        )

    @pytest.mark.usefixtures("box")
    def test_a_word_typing_has_already_picked_is_not_picked_again(
        self, screen: SearchScreen
    ) -> None:
        screen._active_mode = SearchScreenMode.WORD
        screen._selected_word = "gyros"  # its lone match, picked as the box was filled
        with (
            patch.object(screen, "_on_word_chip_selected") as picked,
            patch.object(screen, "_get_active_result_rows", return_value=[]),
            patch.object(screen, "_nav_back_to_chips") as to_chips,
        ):
            screen._show_handed_off(HandOff(SearchScreenMode.WORD, "gyros", pick=True))
        picked.assert_not_called()
        to_chips.assert_called_once_with()

    @pytest.mark.usefixtures("box")
    @pytest.mark.parametrize(
        ("mode", "state", "picked_again"),
        [
            (SearchScreenMode.TAG, {}, True),
            (SearchScreenMode.TAG, {"_selected_tag": "Gyro Gearloose"}, False),
            (
                SearchScreenMode.TAG,
                {"_selected_tag": "Gyro Gearloose", "_selected_member": "Little Helper"},
                True,
            ),
            (SearchScreenMode.TAG, {"_selected_tag": "Gyro"}, True),
            (SearchScreenMode.WORD, {}, True),
            (SearchScreenMode.WORD, {"_selected_word": "Gyro Gearloose"}, False),
            (
                SearchScreenMode.WORD,
                {"_selected_word": "Gyro Gearloose", "_word_query": "gyro OR gold"},
                True,
            ),
            (SearchScreenMode.WORD, {"_selected_word": "gyro"}, True),
        ],
        ids=[
            "a tag, none picked",
            "a tag typing picked",
            "a tag picked, with a member of it open",
            "a tag, another picked",
            "a word, none picked",
            "a word typing picked",
            "a word picked, with a query run since",
            "a word, another picked",
        ],
    )
    def test_a_tag_or_word_is_picked_unless_it_alone_is_what_is_listed(
        self,
        screen: SearchScreen,
        mode: SearchScreenMode,
        state: dict[str, str],
        picked_again: bool,
    ) -> None:
        """A member open, or a query run, lists other stories under the same pick."""
        text = "Gyro Gearloose"
        screen._active_mode = mode
        for name, value in state.items():
            setattr(screen, name, value)
        with (
            patch.object(screen, "_on_tag_result_selected") as tag_picked,
            patch.object(screen, "_on_word_chip_selected") as word_picked,
            patch.object(screen, "_get_active_result_rows", return_value=[Button()]),
            patch.object(screen, "_nav_to_results") as to_results,
        ):
            screen._show_handed_off(HandOff(mode, text, pick=True))
        its_pick, the_other = (
            (tag_picked, word_picked) if mode == SearchScreenMode.TAG else (word_picked, tag_picked)
        )
        assert its_pick.call_args_list == ([((text,), {})] if picked_again else [])
        the_other.assert_not_called()
        to_results.assert_called_once_with(once_settled=True)

    def test_with_no_tree_to_ask_a_hand_off_waits_and_nothing_is_raised(
        self, screen: SearchScreen
    ) -> None:
        """A screen not yet wired to the main screen, as it is while that is built."""
        screen.on_hand_off = None
        hand_off = HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True)
        screen._hand_off(hand_off)
        assert screen._pending_hand_off is hand_off

    def test_a_query_is_run_with_nothing_picked_on_the_way(self, screen: SearchScreen) -> None:
        box = TextInput()
        following: list[bool] = []
        box.bind(text=lambda *_: following.append(screen._query_follows))
        screen._active_mode = SearchScreenMode.WORD
        with (
            patch.object(screen, "_active_input", return_value=box),
            patch.object(screen, "_run_word_query") as run,
            patch.object(screen, "_focus_after_query") as focus_after,
        ):
            screen._show_handed_off(HandOff(SearchScreenMode.WORD, "gold NEAR mine", run=True))
        assert following == [True]
        assert screen._query_follows is False
        run.assert_called_once_with("gold NEAR mine")
        focus_after.assert_called_once_with()

    def test_text_already_in_the_box_is_listed_again_as_typed(self, screen: SearchScreen) -> None:
        """Left as it was, the box would keep what was picked from it before.

        The box is the weak proxy the screen's ids hold, which a property will not
        dispatch on: handed the widget itself here, the test passed while the app crashed.
        """
        box = TextInput(text="gold")
        typed: list[str] = []
        box.bind(text=lambda _box, text: typed.append(text))
        screen._active_mode = SearchScreenMode.TITLE
        with (
            patch.object(screen, "_active_input", return_value=box.proxy_ref),
            patch.object(screen, "_nav_to_input"),
        ):
            screen._show_handed_off(HandOff(SearchScreenMode.TITLE, "gold"))
        assert typed == ["gold"]

    def test_a_more_row_leaves_the_text_in_the_box_with_the_keys(
        self, screen: SearchScreen, box: MagicMock
    ) -> None:
        screen._active_mode = SearchScreenMode.TITLE
        with patch.object(screen, "_nav_to_input") as to_input:
            screen._show_handed_off(HandOff(SearchScreenMode.TITLE, "gold"))
        assert box.text == "gold"
        to_input.assert_called_once_with()


class TestNavFocusMarkers:
    """Focus shown by colour rather than a drawn ring still logs, as does the search box."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            _active_mode="Title",
            _selected_tag="",
            _selected_member="",
        ) as bare:
            yield bare

    def test_the_search_box_logs_taking_and_losing_focus(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen.on_search_input_focus(MagicMock(), focused=True)
        screen.on_search_input_focus(MagicMock(), focused=False)
        assert "SearchScreen: Title search box focused." in loguru_sink
        assert "SearchScreen: Title search box unfocused." in loguru_sink

    def test_a_box_losing_focus_after_its_mode_has_gone_is_logged_as_itself(
        self, loguru_sink: list[str]
    ) -> None:
        tag_box = MagicMock()
        ids = _Ids(
            {"all_search_input": MagicMock(), "title_search_input": MagicMock()}
            | {"tag_search_input": tag_box, "word_search_input": MagicMock()}
        )
        with _bare_screen(ids, _active_mode=SearchScreenMode.WORD) as screen:
            screen.on_search_input_focus(tag_box, focused=False)
        assert loguru_sink[-1] == log_markers.SEARCH_BOX_FOCUS.format(mode="Tag", state="unfocused")

    def test_the_clear_button_logs_its_focus(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        clear_button = MagicMock()
        clear_button.text = "x"
        with patch.object(screen, "_get_active_clear_button", return_value=clear_button):
            screen._draw_clear_focus()
        assert 'Nav focus on MagicMock "x".' in loguru_sink

    def test_the_clear_button_gets_its_own_fill_back(self, screen: SearchScreen) -> None:
        clear_button = MagicMock()
        with patch.object(screen, "_get_active_clear_button", return_value=clear_button):
            screen._draw_clear_focus()
            assert clear_button.background_color != search_widgets.CLEAR_BUTTON_COLOR
            screen._clear_clear_focus()
        assert clear_button.background_color == search_widgets.CLEAR_BUTTON_COLOR

    def test_a_focused_tag_chip_logs(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        chips = [MagicMock(), MagicMock()]
        chips[1].text = "Scrooge"
        with patch.object(screen, "_get_main_tag_chip_buttons", return_value=chips):
            screen._update_tag_chip_colors(cast("list", chips), focused_idx=1)
        assert 'Nav focus on MagicMock "Scrooge".' in loguru_sink

    def test_redrawing_chips_without_a_focus_logs_nothing(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        chips = [MagicMock()]
        with patch.object(screen, "_get_main_tag_chip_buttons", return_value=chips):
            screen._update_tag_chip_colors(cast("list", chips))
        assert not [line for line in loguru_sink if line.startswith("Nav focus on")]


class TestSpeakerFilter:
    """One chip, while a word search is listed, opens the list of who says it, with counts."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            _active_mode="Word",
            _search=MagicMock(),
            _selected_word="",
            focus_area=FocusArea.INPUT,
        ) as bare:
            yield bare

    def test_the_offered_speakers_are_the_roster_ones_the_index_has(
        self, screen: SearchScreen
    ) -> None:
        screen._said_by._offered = None  # not read yet
        screen._search.get_speakers.return_value = {
            "none": 900,
            "Scrooge": 50,
            "Donald": 300,
            "narrator": 40,
            "other:Witch Hazel": 12,
            "unknown": 3,
        }
        # Roster order, sentinels other than the narrator left out, `other:` not offered.
        assert screen._said_by.offered() == ["Donald", "Scrooge", "narrator"]
        assert screen._said_by.offered() == ["Donald", "Scrooge", "narrator"]
        screen._search.get_speakers.assert_called_once_with()  # read once

    def test_the_chip_is_a_said_by_chip(self) -> None:
        """Its class is in the focus line the app logs, which the GUI tests match."""
        chip = search_widgets._make_said_by_chip("said by", "Said by: anyone")
        assert type(chip).__name__ == "_SaidByChipButton"
        assert (chip.value, chip.text) == ("said by", "Said by: anyone")

    def test_an_index_without_speakers_offers_no_chip(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._said_by._offered = None
        screen._search.get_speakers.return_value = {}
        screen._selected_word = "money"
        screen._said_by.show()
        assert screen._said_by.row.chips == []
        assert "speakers" not in dict(screen._panel_rows())
        assert log_markers.SPEAKER_FILTER_NO_SPEAKERS in loguru_sink

    def test_the_chip_shows_only_while_a_search_is_listed(self, screen: SearchScreen) -> None:
        _offer_speakers(screen)
        assert screen._said_by.row.chips == []  # nothing searched

        screen._selected_word = "money"
        screen._said_by.show()
        assert _said_by_chip(screen).text == "Said by: anyone"
        assert screen._said_by.row.selected == ""  # not filled: no filter

        screen._said_by.speaker = "narrator"
        screen._said_by.show()
        assert _said_by_chip(screen).text == "Said by: Narrator"
        assert screen._said_by.row.selected == search_widgets._SAID_BY  # filled: a filter

    def test_the_list_counts_each_speakers_stories_most_first(self, screen: SearchScreen) -> None:
        screen._said_by._offered = ["Donald", "Scrooge", "Gyro", "narrator"]
        screen._selected_word = "money"
        screen._search.find_words.return_value = _said_in(
            {
                "Story 1": ["Scrooge", "Donald"],
                "Story 2": ["Scrooge", "narrator"],
                "Story 3": ["Scrooge", "Scrooge"],  # twice in one story: one story
                "Story 4": ["Scrooge", "Donald", "narrator"],
                "Story 5": ["other:Witch Hazel"],  # not offered
            }
        )
        # Gyro, who never says it, is left out; Donald before the narrator, as the roster has.
        assert screen._said_by.story_counts() == [
            ("", 5),
            ("Scrooge", 4),
            ("Donald", 2),
            ("narrator", 2),
        ]

    def test_a_picked_word_is_counted_from_its_one_search(self, screen: SearchScreen) -> None:
        """The list ran it once more for each speaker, on the UI thread, at every opening."""
        screen._said_by._offered = ["Donald", "Scrooge", "Gyro", "narrator"]
        screen._selected_word = "money"
        screen._search.find_words.return_value = _said_in({"A Story": ["Scrooge"]})
        screen._said_by.story_counts()
        screen._search.find_words.assert_called_once_with("money", speaker=None)

    def test_reopening_the_list_on_the_same_search_does_not_search_again(
        self, screen: SearchScreen
    ) -> None:
        screen._said_by._offered = ["Donald", "Scrooge"]
        screen._word_query = "gold mine"
        screen._search.run_word_query.return_value = WordQueryResult(title_dict=_found("A Story"))
        first = screen._said_by.story_counts()
        screen._said_by.speaker = "Scrooge"  # picked from the list, which then opens again
        again = screen._said_by.story_counts()
        assert screen._search.run_word_query.call_count == 3  # anyone, Donald, Scrooge  # noqa: PLR2004
        assert (first, again) == ([("", 1), ("Donald", 1), ("Scrooge", 1)],) * 2

    def test_a_new_search_or_era_is_counted_again(self, screen: SearchScreen) -> None:
        screen._said_by._offered = ["Donald"]
        screen._selected_word = "gold"
        screen._search.find_words.return_value = _said_in(
            {ENUM_TO_STR_TITLE[PIRATE_GOLD]: ["Donald"], ENUM_TO_STR_TITLE[HELMET]: ["Donald"]}
        )
        assert screen._said_by.story_counts() == [("", 2), ("Donald", 2)]
        screen._selected_word = "helmet"
        screen._said_by.story_counts()
        assert screen._search.find_words.call_count == 2  # noqa: PLR2004
        with (
            patch.object(screen, "_rerun_word_results"),
            patch.object(screen, "_rerun_tag_results"),
        ):
            screen._set_era("1951-1954")
        assert screen._said_by.story_counts() == [("", 1), ("Donald", 1)]  # the Helmet, 1951
        assert screen._search.find_words.call_count == 3  # noqa: PLR2004

    def test_the_picked_speaker_stays_listed_at_none(self, screen: SearchScreen) -> None:
        screen._said_by._offered = ["Donald", "Gyro"]
        screen._said_by.speaker = "Gyro"
        screen._selected_word = "money"
        screen._search.find_words.return_value = _said_in({"A Story": ["Donald"]})
        assert screen._said_by.story_counts() == [("", 1), ("Donald", 1), ("Gyro", 0)]

    def test_a_typed_query_is_counted_by_running_it_under_each_speaker(
        self, screen: SearchScreen
    ) -> None:
        """Not from everyone's bubbles: under a speaker, every bubble found must be theirs."""
        screen._said_by._offered = ["Donald", "Scrooge"]
        screen._word_query = "gold mine"
        stories = {None: 3, "Donald": 0, "Scrooge": 1}
        screen._search.run_word_query.side_effect = lambda _q, speaker, **_kw: WordQueryResult(
            title_dict=_found(*(f"Story {i}" for i in range(stories[speaker])))
        )
        assert screen._said_by.story_counts() == [("", 3), ("Scrooge", 1)]
        assert [c.kwargs["speaker"] for c in screen._search.run_word_query.call_args_list] == [
            None,
            "Donald",
            "Scrooge",
        ]

    def test_the_counts_are_in_the_era(self, screen: SearchScreen) -> None:
        screen._said_by._offered = ["Donald"]
        screen._selected_word = "gold"
        screen._search.find_words.return_value = _said_in(
            {ENUM_TO_STR_TITLE[PIRATE_GOLD]: ["Donald"], ENUM_TO_STR_TITLE[HELMET]: ["Donald"]}
        )
        with (
            patch.object(screen, "_rerun_word_results"),
            patch.object(screen, "_rerun_tag_results"),
        ):
            screen._set_era("1951-1954")
        assert screen._said_by.story_counts() == [("", 1), ("Donald", 1)]  # the Helmet, 1951

    def test_the_chip_opens_the_list_of_who_says_it(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))

        speaker_list = cast("FakeSpeakerList", screen._said_by.dropdown)
        assert speaker_list.is_open
        assert [(r.text, r.count_text, r.selected) for r in speaker_list.rows] == [
            ("anyone", "3", False),
            ("Donald", "2", True),  # the one picked now
            ("Scrooge", "1", False),
        ]
        assert screen._said_by.row.selected == search_widgets._SAID_BY  # still filled
        assert log_markers.SPEAKER_LIST_OPENED.format(count=2) in loguru_sink
        assert screen._focus.area == "input"  # a click: the keyboard stays where it was

    def test_a_list_the_mouse_opened_is_open_without_the_keys(self, screen: SearchScreen) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        assert screen.has_list_open_without_the_keys() is True
        screen.close_open_list()
        assert screen.has_list_open_without_the_keys() is False

    def test_the_keys_taken_onto_the_list_land_on_the_speaker_picked_now(
        self, screen: SearchScreen
    ) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        on_exit = MagicMock()
        with patch.object(screen._said_by, "_update_dropdown_focus"):
            screen.take_keys_onto_open_list(on_exit)
        assert screen._focus.active is True
        assert screen._nav_on_exit_request is on_exit
        assert screen._focus.area == "said_by_list"
        assert screen._said_by._dropdown_nav_mode is True
        assert screen._said_by._dropdown_focused_idx == 1  # Donald, the one picked now
        assert screen.has_list_open_without_the_keys() is False

    def test_the_ring_on_the_list_is_scrolled_into_view(self, screen: SearchScreen) -> None:
        """A short window cuts the list short: Down past its last visible row scrolls it."""
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        speaker_list = cast("FakeSpeakerList", screen._said_by.dropdown)
        with (
            patch.object(reader_keyboard_nav, "draw_focus_highlight"),
            patch.object(reader_keyboard_nav, "clear_focus_highlight"),
        ):
            screen._said_by.take_keys_onto_list()
            assert speaker_list.scrolled_to is speaker_list.rows[1]  # Donald, picked now
            screen._said_by.handle_list_key(search_screen.KEY_DOWN)
        assert speaker_list.scrolled_to is speaker_list.rows[2]

    def test_the_keys_taken_onto_the_list_leave_no_ring_behind(self, screen: SearchScreen) -> None:
        """The ring was on the era row when the mouse opened the list: one focus mark, not two."""
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        screen._focus.area = FocusArea.ERA
        screen._era_rows["Word"].enter_focus(0)
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        with (
            patch.object(screen._said_by, "_update_dropdown_focus"),
            patch.object(screen, "_clear_result_focus"),
            patch.object(screen, "_clear_chip_focus"),
            patch.object(screen, "_clear_clear_focus"),
        ):
            screen.take_keys_onto_open_list(MagicMock())
        assert screen._era_rows["Word"].focused is None
        assert screen._focus.area == "said_by_list"

    def test_leaving_the_screen_closes_a_list_the_keys_are_on(self, screen: SearchScreen) -> None:
        """Closed later, the list gave the keys to its chip on a screen without them."""
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        with (
            patch.object(screen._said_by, "_update_dropdown_focus"),
            patch.object(screen, "_clear_result_focus"),
            patch.object(screen, "_clear_chip_focus"),
            patch.object(screen, "_clear_clear_focus"),
            patch.object(screen, "_blur_all_inputs"),
        ):
            screen.take_keys_onto_open_list(MagicMock())
            screen.exit_nav_focus()
        assert not cast("FakeSpeakerList", screen._said_by.dropdown).is_open
        assert screen._said_by._dropdown_nav_mode is False
        assert screen._said_by.row.focused is None
        assert (screen._focus.active, screen._focus.area) == (False, "input")

    @pytest.mark.parametrize("leave", ["exit_nav_focus", "hide"])
    def test_a_list_that_closes_a_moment_later_gives_the_chip_no_keys(
        self, screen: SearchScreen, loguru_sink: list[str], leave: str
    ) -> None:
        """Kivy tells of the close a moment after it is asked: the screen has left by then."""
        screen._selected_word = "money"
        _offer_speakers(screen, "Donald")
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        speaker_list = cast("FakeSpeakerList", screen._said_by.dropdown)
        with (
            patch.object(screen._said_by, "_update_dropdown_focus"),
            patch.object(screen, "_clear_result_focus"),
            patch.object(screen, "_clear_chip_focus"),
            patch.object(screen, "_clear_clear_focus"),
            patch.object(screen, "_blur_all_inputs"),
            patch.object(speaker_list, "closes_later", new=True),
        ):
            screen.take_keys_onto_open_list(MagicMock())
            if leave == "hide":
                screen.on_is_visible(screen, value=False)
            screen.exit_nav_focus()
            assert speaker_list.is_open  # Kivy has not closed it yet
            loguru_sink.clear()
            speaker_list.finish_closing()
        assert not speaker_list.is_open
        assert screen._said_by.row.focused is None
        assert (screen._focus.active, screen._focus.area) == (False, "input")
        assert not [line for line in loguru_sink if "Nav focus" in line]

    def test_picking_a_speaker_reruns_the_search_filtered(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen)
        screen._search.find_words.return_value = {"A Title": MagicMock()}
        with (
            patch.object(screen, "_build_word_results", return_value=[]),
            patch.object(screen, "_populate_word_results_layout"),
        ):
            _pick_speaker(screen, "Scrooge")

        screen._search.find_words.assert_called_once_with("money", speaker="Scrooge")
        assert not cast("FakeSpeakerList", screen._said_by.dropdown).is_open
        assert _said_by_chip(screen).text == "Said by: Scrooge"
        assert 'Word search: speaker filter "Scrooge".' in loguru_sink  # the line is unchanged

    def test_anyone_lifts_the_filter(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Scrooge")
        screen._search.find_words.return_value = {"A Title": MagicMock()}
        with (
            patch.object(screen, "_build_word_results", return_value=[]),
            patch.object(screen, "_populate_word_results_layout"),
        ):
            _pick_speaker(screen, "")

        screen._search.find_words.assert_called_once_with("money", speaker=None)
        assert screen._said_by.speaker == ""
        assert log_markers.SPEAKER_FILTER_SET.format(speaker="All") in loguru_sink

    def test_clear_resets_the_filter_and_hides_the_chip(self, screen: SearchScreen) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Scrooge")
        screen.on_word_clear()
        assert (screen._said_by.speaker, screen._said_by.row.chips) == ("", [])

    def test_editing_the_box_hides_the_chip_with_the_results(self, screen: SearchScreen) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen, "Scrooge")
        screen._search.get_words_matching.return_value = TermMatches([], 0)
        screen.on_word_search_text("mon")
        assert screen._said_by.row.chips == []
        assert screen._said_by.speaker == "Scrooge"  # kept for the next word

    def test_the_list_closes_with_the_screen(self, screen: SearchScreen) -> None:
        screen._selected_word = "money"
        _offer_speakers(screen)
        with patch.object(screen._said_by, "story_counts", return_value=_SPEAKER_COUNTS):
            press(_said_by_chip(screen))
        screen.on_is_visible(screen, value=False)
        assert not cast("FakeSpeakerList", screen._said_by.dropdown).is_open

    @staticmethod
    def _stories_by(says: dict[str | None, int]) -> object:
        """Return a find_words stand-in: so many stories for each speaker (None: anyone)."""
        return lambda _word, speaker: {f"Story {i}": MagicMock() for i in range(says[speaker])}

    @pytest.mark.parametrize(
        ("says", "speaker_after", "stories"),
        [
            ({"Gladstone": 0, None: 4}, "", 4),  # he never says it, others do: lifted
            ({"Gladstone": 2, None: 4}, "Gladstone", 2),  # he says it: kept
            ({"Gladstone": 0, None: 0}, "Gladstone", 0),  # nobody says it: not his doing
        ],
        ids=["lifted", "kept", "nobody"],
    )
    def test_a_new_word_keeps_the_speaker_only_if_they_say_it(
        self,
        screen: SearchScreen,
        loguru_sink: list[str],
        says: dict[str | None, int],
        speaker_after: str,
        stories: int,
    ) -> None:
        screen._said_by.speaker = "Gladstone"
        screen._search.find_words.side_effect = self._stories_by(says)
        with patch.object(screen, "_list_word_stories") as listed:
            screen._on_word_chip_selected("bumps-a-daisy")
        assert screen._said_by.speaker == speaker_after
        assert len(listed.call_args.args[0]) == stories
        lifted = log_markers.SPEAKER_FILTER_LIFTED.format(speaker="Gladstone", text="bumps-a-daisy")
        assert (lifted in loguru_sink) == (speaker_after == "")

    def test_a_filter_changed_under_the_same_word_is_never_lifted(
        self, screen: SearchScreen
    ) -> None:
        """An era or scope the speaker says none of lists nothing, as asked."""
        screen._said_by.speaker = "Gladstone"
        screen._selected_word = "bumps-a-daisy"
        screen._search.find_words.side_effect = self._stories_by({"Gladstone": 0, None: 4})
        with patch.object(screen, "_list_word_stories") as listed:
            screen._rerun_word_results()
        assert screen._said_by.speaker == "Gladstone"
        assert listed.call_args.args[0] == {}

    def test_a_new_query_the_speaker_says_none_of_lifts_the_filter(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._said_by.speaker = "Gladstone"
        screen._search.run_word_query.side_effect = lambda _q, speaker, **_kw: WordQueryResult(
            title_dict=_found()
            if speaker
            else _found(ENUM_TO_STR_TITLE[HELMET], ENUM_TO_STR_TITLE[PIRATE_GOLD])
        )
        with patch.object(screen, "_list_query_words"), patch.object(screen, "_list_word_stories"):
            screen._run_word_query("bumps-a-daisy AND hat")
        assert screen._said_by.speaker == ""
        assert log_markers.WORD_QUERY_RUN.format(text="bumps-a-daisy AND hat", count=2) in (
            loguru_sink
        )

    def test_a_query_counts_the_stories_it_lists(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        """A story the app has no title for is not listed, so not counted either."""
        helmet = ENUM_TO_STR_TITLE[HELMET]
        screen._search.run_word_query.return_value = WordQueryResult(
            title_dict=_found("A Title Since Renamed", helmet)
        )
        with (
            patch.object(screen, "_list_query_words"),
            patch.object(screen, "_list_word_stories") as listed,
        ):
            screen._run_word_query("gold")
        assert list(listed.call_args.args[0]) == [helmet]
        assert log_markers.WORD_QUERY_RUN.format(text="gold", count=1) in loguru_sink
        assert loguru_sink.count('No title "A Title Since Renamed" for the search "gold".') == 1

    def test_a_new_query_nobody_says_keeps_the_speaker(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        """Not the speaker's doing: lifting the filter would find nothing either."""
        screen._said_by.speaker = "Gladstone"
        screen._search.run_word_query.return_value = WordQueryResult(title_dict=_found())
        with patch.object(screen, "_list_query_words"), patch.object(screen, "_list_word_stories"):
            screen._run_word_query("bumps-a-daisy AND hat")
        assert screen._said_by.speaker == "Gladstone"
        assert screen._search.run_word_query.call_count == 2  # noqa: PLR2004
        lifted = log_markers.SPEAKER_FILTER_LIFTED.format(
            speaker="Gladstone", text="bumps-a-daisy AND hat"
        )
        assert lifted not in loguru_sink

    def test_bubbles_popup_is_told_the_filter(self, screen: SearchScreen) -> None:
        screen._said_by.speaker = "Scrooge"
        screen._selected_word = "money"
        screen._speech_bubble_popup = MagicMock()
        screen._font_manager = MagicMock()
        info = MagicMock()
        with patch.object(search_screen, "show_speech_bubbles_popup") as show:
            screen._show_word_speech_bubbles("A Title", info)
        assert show.call_args.kwargs["speaker"] == "Scrooge"

    def test_bubbles_popup_gets_no_speaker_when_unfiltered(self, screen: SearchScreen) -> None:
        screen._selected_word = "money"
        screen._speech_bubble_popup = MagicMock()
        screen._font_manager = MagicMock()
        with patch.object(search_screen, "show_speech_bubbles_popup") as show:
            screen._show_word_speech_bubbles("A Title", MagicMock())
        assert show.call_args.kwargs["speaker"] is None


class TestTheScreensSpeakerFilter:
    """The screen hands its filter its own search: each thing the filter asks reaches it."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(_active_mode="Word", _search=MagicMock(), _selected_word="money") as bare:
            yield bare

    def test_the_filter_reads_the_screen_and_tells_it_of_a_pick(self, screen: SearchScreen) -> None:
        screen._search.get_speakers.return_value = {"Donald", "Scrooge"}
        with (
            patch.object(search_said_by, "_make_said_by_chip", stand_in_chip),
            patch.object(search_said_by, "ReaderDropDown", FakeSpeakerList),
            patch.object(SearchScreen, "_find_word_stories", return_value=_found("A")) as find,
            patch.object(SearchScreen, "_rerun_word_results") as rerun,
        ):
            said_by = screen._make_said_by(MagicMock())
            assert said_by.offered() == ["Donald", "Scrooge"]  # the index's, in roster order
            said_by.show()
            press(cast("MagicMock", said_by.row.chips[0]))  # counts the search's stories
            assert find.call_args_list[0].args == (None,)
            cast("FakeSpeakerList", said_by.dropdown).select("Donald")
            rerun.assert_called_once_with()
        assert said_by._searched() == ("", "money", None)
        assert said_by._focus is screen._focus


class TestSpeakerChipKeys:
    """The speaker chip is a nav stop between the word list and the results; Enter opens its list.

    Ten-foot rule: everything below is reachable with only the arrows, Enter
    and Escape.
    """

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            None,
            patch.object(SaidByFilter, "story_counts", return_value=_SPEAKER_COUNTS),
            patch.object(SearchScreen, "_rerun_word_results"),
            nav="speakers",
            _active_mode="Word",
            _selected_word="money",
        ) as bare:
            # A chip that Enter presses, as a Kivy button's trigger_action does.
            bare._said_by.row = ChipRow(MagicMock(), _live_chip, bare._said_by._on_chip_pressed)
            _offer_speakers(bare, "Donald")
            bare._said_by.row.enter_focus()
            yield bare

    @staticmethod
    def _list(screen: SearchScreen) -> FakeSpeakerList:
        return cast("FakeSpeakerList", screen._said_by.dropdown)

    def test_enter_opens_the_list_on_the_speaker_picked_now(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert self._list(screen).is_open
        assert screen._focus.area == "said_by_list"
        assert screen._said_by._dropdown_focused_idx == 1  # Donald
        assert screen._said_by.row.focused is None
        assert loguru_sink[-1] == 'Nav focus on _SaidByItem "Donald".'

    def test_enter_with_a_speaker_no_longer_listed_opens_the_list_on_anyone(
        self, screen: SearchScreen
    ) -> None:
        """A new search can leave the picked speaker out of those offered."""
        screen._said_by.speaker = "Gyro"  # picked before; not among Donald and Scrooge
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert self._list(screen).is_open
        assert screen._focus.area == "said_by_list"
        assert screen._said_by._dropdown_focused_idx == 0  # anyone

    def test_down_and_enter_pick_a_speaker_and_return_to_the_chip(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen.handle_key(search_screen.KEY_ENTER)
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert loguru_sink[-1] == 'Nav focus on _SaidByItem "Scrooge".'
        assert screen.handle_key(search_screen.KEY_ENTER) is True

        assert screen._said_by.speaker == "Scrooge"
        assert log_markers.SPEAKER_FILTER_SET.format(speaker="Scrooge") in loguru_sink
        assert not self._list(screen).is_open
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)
        assert _said_by_chip(screen).text == "Said by: Scrooge"

    def test_escape_closes_the_list_and_keeps_the_filter(self, screen: SearchScreen) -> None:
        screen.handle_key(search_screen.KEY_ENTER)
        screen.handle_key(search_screen.KEY_DOWN)
        assert screen.handle_key(KEY_ESCAPE) is True
        assert screen._said_by.speaker == "Donald"
        assert not self._list(screen).is_open
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)

    def test_the_open_list_keeps_every_key(self, screen: SearchScreen) -> None:
        screen.handle_key(search_screen.KEY_ENTER)
        for key in (search_screen.KEY_LEFT, search_screen.KEY_RIGHT, ord("a")):
            assert screen.handle_key(key) is True
        assert screen._focus.area == "said_by_list"

    def test_right_stays_on_the_chip(self, screen: SearchScreen) -> None:
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)

    def test_left_returns_to_the_word_list(self, screen: SearchScreen) -> None:
        word_chips = [MagicMock(text="cash"), MagicMock(text="money")]
        with (
            patch.object(screen, "_get_word_chip_buttons", return_value=word_chips),
            patch.object(screen, "_draw_chip_focus") as draw,
        ):
            assert screen.handle_key(search_screen.KEY_LEFT) is True

        assert screen._focus.area == "tags"
        assert screen._focus.chip_index == 1  # back on the selected word
        assert screen._said_by.row.focused is None
        draw.assert_called_once()

    def test_left_stays_without_a_word_list(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_get_word_chip_buttons", return_value=[]):
            assert screen.handle_key(search_screen.KEY_LEFT) is True
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)

    def test_down_goes_to_the_stories_under_the_chip(self, screen: SearchScreen) -> None:
        with (
            patch.object(screen, "_get_active_result_rows", return_value=[MagicMock()]),
            patch.object(screen, "_draw_result_focus") as draw,
        ):
            assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "results"
        assert screen._said_by.row.focused is None
        draw.assert_called_once_with()

    def test_up_goes_to_the_era_row_over_the_chip(self, screen: SearchScreen) -> None:
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "era"
        assert screen._era_rows["Word"].focused == 0  # on All years, the one picked
        assert screen._said_by.row.focused is None

    def test_escape_leaves_the_screen(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_nav_escape") as escape:
            assert screen.handle_key(KEY_ESCAPE) is True
        escape.assert_called_once_with()

    def test_other_keys_are_not_the_chips(self, screen: SearchScreen) -> None:
        assert screen.handle_key(ord("a")) is False

    @pytest.mark.parametrize("has_chip", [True, False], ids=["chip", "no-chip"])
    def test_right_from_the_word_list_lands_on_the_era_row_first(
        self, screen: SearchScreen, has_chip: bool
    ) -> None:
        screen._said_by.row.clear_focus()
        if not has_chip:
            screen._said_by.row.set_options([])
        screen._focus.area = FocusArea.TAGS
        with (
            patch.object(screen, "_get_active_chip_buttons", return_value=[MagicMock()]),
            patch.object(screen, "_clear_chip_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert (screen._focus.area, screen._era_rows["Word"].focused) == ("era", 0)

    def test_down_from_the_era_is_the_chip(self, screen: SearchScreen) -> None:
        screen._said_by.row.clear_focus()
        screen._nav_enter_era()
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)

    def test_up_from_the_first_result_climbs_to_the_chip_then_the_era(
        self, screen: SearchScreen
    ) -> None:
        screen._said_by.row.clear_focus()
        screen._focus.area = FocusArea.RESULTS
        with (
            patch.object(screen, "_get_active_result_rows", return_value=[MagicMock()]),
            patch.object(screen, "_clear_result_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen._said_by.row.focused) == ("speakers", 0)
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "era"

    def test_up_from_the_era_is_the_box(self, screen: SearchScreen) -> None:
        screen._said_by.row.set_options([])
        screen._nav_enter_era()
        with patch.object(screen, "_focus_active_input") as focus:
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"
        focus.assert_called_once_with()


class TestEra:
    """One era for both searches: it narrows what each lists, and a row in each panel picks it."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="tags",
            _active_mode="Tag",
            _search=MagicMock(),
            _tag_titles=[],
            on_search_results_title_changed=None,
            _selected_tag="",
            _selected_member="",
            _current_tag=None,
            _selected_word="",
            _word_search_results=[],
        ) as bare:
            bare._search.get_title_display_strings.side_effect = lambda ts: [t.name for t in ts]
            yield bare

    @staticmethod
    def _pick_era(screen: SearchScreen, index: int) -> None:
        press(cast("MagicMock", screen._era_rows["Tag"].chips[index]))

    def test_a_tag_lists_only_its_stories_in_the_era(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search.resolve_tag.return_value = (Tags.GYRO_GEARLOOSE, [PIRATE_GOLD, HELMET])
        screen._show_tag_titles("Gyro Gearloose")
        assert screen._tag_titles == [PIRATE_GOLD.name, HELMET.name]

        self._pick_era(screen, 2)  # 1951-54
        assert screen._tag_titles == [HELMET.name]  # listed again, in the era
        assert loguru_sink[-1] == log_markers.TAG_TITLES_LISTED.format(
            tag="Gyro Gearloose", count=1
        )

    def test_an_era_that_leaves_nothing_says_so(self, screen: SearchScreen) -> None:
        screen._search.resolve_tag.return_value = (Tags.GYRO_GEARLOOSE, [HELMET])
        self._pick_era(screen, 1)  # 1942-46
        screen._show_tag_titles("Gyro Gearloose")
        added = [c.args[0] for c in screen.ids.tag_title_results_layout.add_widget.call_args_list]
        assert added[-1].text == "None in 1942-46"

    def test_combined_tags_list_only_their_stories_in_the_era(self, screen: SearchScreen) -> None:
        screen._search.titles_for_tag_selection.return_value = [PIRATE_GOLD, HELMET]
        self._pick_era(screen, 1)  # 1942-46
        screen._toggle_tag_basket("Gyro")
        assert screen._tag_titles == [PIRATE_GOLD.name]

    def test_a_picked_word_lists_only_its_stories_in_the_era(self, screen: SearchScreen) -> None:
        screen._active_mode = "Word"
        screen._search.find_words.return_value = {
            ENUM_TO_STR_TITLE[PIRATE_GOLD]: TitleInfo(1),
            ENUM_TO_STR_TITLE[HELMET]: TitleInfo(11),
        }
        self._pick_era(screen, 2)  # 1951-54
        with patch.object(screen, "_list_word_stories") as listed:
            screen._show_word_results("gold")
        assert list(listed.call_args.args[0]) == [ENUM_TO_STR_TITLE[HELMET]]

    def test_a_typed_query_is_run_in_the_era(self, screen: SearchScreen) -> None:
        screen._search.run_word_query.return_value = WordQueryResult()
        self._pick_era(screen, 2)
        screen._run_word_query("gold -mine")
        assert screen._search.run_word_query.call_args.kwargs["search_filter"] == SearchFilter(
            years=(1951, 1954)
        )

    def test_picking_an_era_logs_it_shows_it_in_both_rows_and_lists_both_again(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with (
            patch.object(screen, "_rerun_tag_results") as tags_again,
            patch.object(screen, "_rerun_word_results") as words_again,
        ):
            self._pick_era(screen, 2)
            self._pick_era(screen, 2)  # the same again: nothing to do
        assert loguru_sink.count(log_markers.ERA_FILTER_SET.format(era="1951-54")) == 1
        assert screen._era_rows["Word"].selected == "1951-1954"
        tags_again.assert_called_once_with()
        words_again.assert_called_once_with()

    @pytest.mark.parametrize("mode", ["Tag", "Word"])
    def test_clear_lifts_the_era(self, screen: SearchScreen, mode: str) -> None:
        self._pick_era(screen, 2)
        screen._active_mode = mode
        screen.on_tag_clear() if mode == "Tag" else screen.on_word_clear()
        assert (screen._era.years, screen._era_rows["Word"].selected) == (None, "")

    # --- keys, in the tag search ---

    def test_right_from_a_tag_reaches_the_era_row_down_the_stories(
        self, screen: SearchScreen
    ) -> None:
        with (
            patch.object(screen, "_get_active_chip_buttons", return_value=[MagicMock()]),
            patch.object(screen, "_clear_chip_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert (screen._focus.area, screen._era_rows["Tag"].focused) == ("era", 0)
        with (
            patch.object(screen, "_get_active_result_rows", return_value=[MagicMock()]),
            patch.object(screen, "_draw_result_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "results"

    def test_the_tag_era_rows_ways_out(self, screen: SearchScreen) -> None:
        screen._nav_enter_era()
        with patch.object(screen, "_focus_active_input"):
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"

        screen._nav_enter_era()
        with (
            patch.object(screen, "_get_tag_chip_buttons", return_value=[MagicMock(text="x")]),
            patch.object(screen, "_draw_chip_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_LEFT) is True  # off All years
        assert screen._focus.area == "tags"

    def test_enter_on_an_era_picks_it_and_stays(self, screen: SearchScreen) -> None:
        screen._nav_enter_era()
        screen.handle_key(search_screen.KEY_RIGHT)
        with (
            patch.object(screen, "_rerun_tag_results"),
            patch.object(screen, "_rerun_word_results"),
        ):
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert (screen._era.label, screen._focus.area) == ("1942-46", "era")


class TestTagScope:
    """The word search can be limited to the stories of the tags the tag search selected."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="era",
            _active_mode="Word",
            _search=MagicMock(),
            # A word listed in two stories, one of them the tag's: the scope would narrow.
            _selected_word="gold",
            _word_search_results=[],
            on_search_results_title_changed=None,
        ) as bare:
            bare._search.resolve_tag.return_value = (Tags.GYRO_GEARLOOSE, [PIRATE_GOLD, HELMET])
            bare._search.titles_for_tag_selection.return_value = [HELMET]
            bare._search.run_word_query.return_value = WordQueryResult()
            bare._search.find_words.return_value = {
                ENUM_TO_STR_TITLE[HELMET]: TitleInfo(11, {"3": PageInfo("3", [])}),
                ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]: TitleInfo(7, {"5": PageInfo("5", [])}),
            }
            yield bare

    @staticmethod
    def _scope_chips(screen: SearchScreen) -> list[MagicMock]:
        return cast("list[MagicMock]", screen._scope_row.chips)

    def test_no_tags_selected_offers_no_scope(self, screen: SearchScreen) -> None:
        screen._refresh_tag_scope()
        assert screen._scope_row.chips == []
        assert "scope" not in dict(screen._panel_rows())

    def test_the_tag_listed_alone_is_offered(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        assert [(c.value, c.text) for c in self._scope_chips(screen)] == [
            ("", "Everywhere"),
            ("tags", "Only in: Gyro Gearloose"),
        ]
        assert screen._scope.titles == frozenset(
            ENUM_TO_STR_TITLE[t] for t in (PIRATE_GOLD, HELMET)
        )
        assert screen._scope_row.selected == ""  # offered, not in force

    def test_picked_tags_come_before_the_one_listed(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._tag_basket.toggle("Scrooge")
        screen._tag_basket.toggle("Christmas")
        screen._tag_basket.cycle("Christmas")
        screen._refresh_tag_scope()
        assert self._scope_chips(screen)[1].text == "Only in: Scrooge -Christmas"
        assert screen._scope.titles == frozenset({ENUM_TO_STR_TITLE[HELMET]})

    def test_a_long_selection_is_shortened_on_its_chip(self, screen: SearchScreen) -> None:
        for tag in ("Scrooge", "Gyro Gearloose", "The Beagle Boys", "Gladstone"):
            screen._tag_basket.toggle(tag)
        screen._refresh_tag_scope()
        label = self._scope_chips(screen)[1].text
        assert label.startswith("Only in: Scrooge")
        assert label.endswith("…")
        assert len(label) <= 40  # noqa: PLR2004

    def test_only_in_limits_a_typed_query_and_a_picked_word(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        screen._word_query = "gold -mine"
        press(self._scope_chips(screen)[1])

        titles = frozenset(ENUM_TO_STR_TITLE[t] for t in (PIRATE_GOLD, HELMET))
        listing = screen._search.run_word_query.call_args_list[0]  # then the row's count
        assert listing.kwargs["search_filter"] == SearchFilter(tag_titles=titles)
        assert log_markers.WORD_TAG_FILTER_SET.format(tags="Gyro Gearloose") in loguru_sink

        screen._word_query = ""
        screen._search.find_words.return_value = {
            ENUM_TO_STR_TITLE[HELMET]: TitleInfo(11),
            ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]: TitleInfo(7),
        }
        with patch.object(screen, "_list_word_stories") as listed:
            screen._show_word_results("gold")
        assert list(listed.call_args.args[0]) == [ENUM_TO_STR_TITLE[HELMET]]

    def test_the_scope_and_the_era_filter_together(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        press(self._scope_chips(screen)[1])
        screen._era.select("1951-1954")
        assert screen._word_search_filter() == SearchFilter(
            years=(1951, 1954), tag_titles=screen._scope.titles
        )

    def test_everywhere_lifts_the_limit(self, screen: SearchScreen, loguru_sink: list[str]) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        press(self._scope_chips(screen)[1])
        press(self._scope_chips(screen)[0])
        assert screen._word_search_filter() is None
        assert log_markers.WORD_TAG_FILTER_SET.format(tags="Everywhere") in loguru_sink

    def test_a_scope_in_force_follows_the_tags_or_lifts_with_them(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        press(self._scope_chips(screen)[1])
        screen._tag_basket.toggle("Scrooge")  # picked since: the scope follows
        with patch.object(screen, "_rerun_word_results") as again:
            screen._refresh_tag_scope()
        again.assert_called_once_with()
        assert screen._scope.titles == frozenset({ENUM_TO_STR_TITLE[HELMET]})

        screen._tag_basket.clear()
        screen._listed_tag = ""
        with patch.object(screen, "_rerun_word_results") as again:
            screen._refresh_tag_scope()
        again.assert_called_once_with()
        assert (screen._scope_row.chips, screen._word_search_filter()) == ([], None)
        assert loguru_sink[-1] == log_markers.WORD_TAG_FILTER_SET.format(tags="Everywhere")

    def test_entering_the_word_search_refreshes_the_scope(self, screen: SearchScreen) -> None:
        with patch.object(screen, "_refresh_tag_scope") as refresh:
            screen.set_mode("Word")
            screen.set_mode("Tag")
        refresh.assert_called_once_with()

    @staticmethod
    def _found_in(*titles: Titles) -> dict[str, TitleInfo]:
        return {ENUM_TO_STR_TITLE[t]: TitleInfo(1, {"1": PageInfo("1", [])}) for t in titles}

    @pytest.mark.parametrize(
        ("found", "offered"),
        [
            ((HELMET, Titles.LOST_IN_THE_ANDES), True),  # the tag's and another: it narrows
            ((HELMET, PIRATE_GOLD), False),  # all the tag's: Only in would change nothing
            ((Titles.LOST_IN_THE_ANDES,), False),  # none the tag's: Only in would list nothing
        ],
        ids=["some", "all", "none"],
    )
    def test_the_scope_is_offered_only_while_it_would_narrow_the_list(
        self, screen: SearchScreen, found: tuple[Titles, ...], *, offered: bool
    ) -> None:
        screen._listed_tag = "Gyro Gearloose"  # tags Pirate Gold and the Helmet
        screen._search.find_words.return_value = self._found_in(*found)
        screen._refresh_tag_scope()
        assert bool(screen._scope_row.chips) is offered
        assert ("scope" in dict(screen._panel_rows())) is offered

    def test_each_choice_counts_its_stories(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        assert screen._scope_counts == {"": 2, "tags": 1}  # the fixture's word: 2, 1 the tag's
        chip = screen._make_scope_chip("tags", "Only in: Gyro Gearloose")
        assert (type(chip).__name__, chip.text, chip.count_text) == (
            "_ScopeChipButton",
            "Only in: Gyro Gearloose",
            "1",
        )

    def test_a_scope_in_force_stays_offered_when_it_no_longer_narrows(
        self, screen: SearchScreen
    ) -> None:
        """So it can be lifted: a new word all of whose stories are the tag's."""
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        press(self._scope_chips(screen)[1])
        screen._search.find_words.return_value = self._found_in(HELMET, PIRATE_GOLD)
        screen._show_scope_row()
        assert [c.value for c in self._scope_chips(screen)] == ["", "tags"]

    def test_the_chip_the_keyboard_is_on_keeps_it_when_the_row_is_relisted(
        self, screen: SearchScreen
    ) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        screen._scope_row.enter_focus(1)
        screen._show_scope_row()
        assert screen._scope_row.focused == 1

    @pytest.mark.parametrize("how", ["box emptied", "clear button", "picked words emptied"])
    def test_the_scope_goes_with_the_results_it_counted(
        self, screen: SearchScreen, how: str
    ) -> None:
        """Its chips and counts are the listed search's: when that empties, so does the row."""
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        assert screen._scope_row.chips  # offered, with its counts
        screen._search.get_words_matching.return_value = TermMatches([], 0)
        if how == "box emptied":
            screen.on_word_search_text("")
        elif how == "clear button":
            screen.on_word_clear()
        else:
            screen._selected_word = ""
            screen._word_query = '"gold"'  # the picked words' query, its last word then taken out
            screen._basket_results = True
            screen._run_basket()
        assert screen._scope_row.chips == []

    def test_clear_lifts_a_scope_in_force(self, screen: SearchScreen) -> None:
        """The next word is searched everywhere: the row went, and its choice with it."""
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        press(self._scope_chips(screen)[1])
        assert screen._word_search_filter() is not None

        screen.on_word_clear()

        assert screen._scope_row.selected == search_screen.EVERYWHERE
        assert screen._word_search_filter() is None

    def test_nothing_searched_offers_no_scope(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._selected_word = ""
        screen._refresh_tag_scope()
        assert screen._scope_row.chips == []
        screen._search.find_words.assert_not_called()

    def test_the_scope_is_counted_in_the_era_and_under_the_speaker(
        self, screen: SearchScreen
    ) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._said_by.speaker = "Gyro"
        screen._era.select("1951-1954")  # the Andes (1948) is out: the Helmet alone is left
        screen._refresh_tag_scope()
        assert screen._scope_row.chips == []  # all that is left is the tag's
        assert screen._search.find_words.call_args.kwargs["speaker"] == "Gyro"

    def test_the_row_shown_again_searches_again_only_for_a_changed_search(
        self, screen: SearchScreen
    ) -> None:
        """Every listing shows the row again: an unchanged search is not run again."""
        screen._listed_tag = "Gyro Gearloose"
        searches = []
        screen._refresh_tag_scope()
        screen._show_scope_row()
        searches.append(screen._search.find_words.call_count)
        screen._said_by.speaker = "Gyro"
        screen._show_scope_row()
        searches.append(screen._search.find_words.call_count)
        assert searches == [1, 2]

    def test_the_scope_row_sits_between_the_era_and_the_stories(self, screen: SearchScreen) -> None:
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        screen._nav_enter_era()
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert (screen._focus.area, screen._scope_row.focused) == ("scope", 0)
        with (
            patch.object(screen, "_get_active_result_rows", return_value=[MagicMock()]),
            patch.object(screen, "_draw_result_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_DOWN) is True
            assert screen._focus.area == "results"
            with patch.object(screen, "_clear_result_focus"):
                assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "scope"
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "era"

    @pytest.mark.parametrize(
        "key", [search_screen.KEY_DOWN, search_screen.KEY_RIGHT], ids=["down", "right"]
    )
    def test_a_key_on_a_scope_row_a_tap_took_away_lands_on_the_era(
        self, screen: SearchScreen, key: int, loguru_sink: list[str]
    ) -> None:
        """A tap that leaves no stories empties the row under the keyboard."""
        screen._listed_tag = "Gyro Gearloose"
        screen._refresh_tag_scope()
        screen._nav_enter_era()
        screen.handle_key(search_screen.KEY_DOWN)
        assert screen._focus.area == "scope"
        screen._scope_row.set_options([])  # as _show_scope_row does when nothing is listed

        assert screen.handle_key(key) is True

        assert screen._focus.area == "era"
        assert screen._era_rows["Word"].focused is not None
        assert log_markers.SEARCH_PANEL_ROW_LOST.format(area="scope") in loguru_sink

    def test_with_no_panel_rows_left_the_key_goes_back_to_the_box(
        self, screen: SearchScreen
    ) -> None:
        screen._focus.area = FocusArea.SCOPE
        screen._active_mode = "Title"  # a search with no panel rows
        with patch.object(screen, "_focus_active_input") as focus_box:
            assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "input"
        focus_box.assert_called_once_with()


class TestClearButtonKeys:
    """The x beside the box is Right from the text's end, in every mode: the remote reaches it."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="input",
        ) as bare:
            yield bare

    @staticmethod
    def _box(screen: SearchScreen, text: str, cursor: int) -> None:
        box = MagicMock(text=text)
        box.cursor_index.return_value = cursor
        screen.ids.__getitem__.side_effect = lambda _id: box

    @pytest.mark.parametrize("mode", ["All", "Title", "Tag", "Word"])
    def test_right_at_the_texts_end_is_the_clear_button(
        self, screen: SearchScreen, mode: str
    ) -> None:
        screen._active_mode = mode
        self._box(screen, "gold", 4)
        with (
            patch.object(screen, "_blur_all_inputs"),
            patch.object(screen, "_draw_clear_focus") as draw,
        ):
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.area == "clear"
        draw.assert_called_once_with()

    def test_right_inside_the_text_moves_the_cursor(self, screen: SearchScreen) -> None:
        screen._active_mode = "Word"
        self._box(screen, "gold", 2)
        assert screen.handle_key(search_screen.KEY_RIGHT) is False  # the box's own key
        assert screen._focus.area == "input"

    def test_right_from_the_clear_button_is_the_results(self, screen: SearchScreen) -> None:
        screen._active_mode = "Word"
        screen._focus.area = FocusArea.CLEAR
        with (
            patch.object(screen, "_get_active_result_rows", return_value=[MagicMock()]),
            patch.object(screen, "_clear_clear_focus"),
            patch.object(screen, "_draw_result_focus") as draw,
        ):
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.area == "results"
        draw.assert_called_once_with()

    def test_with_no_results_the_focus_stays_on_the_clear_button(
        self, screen: SearchScreen
    ) -> None:
        screen._active_mode = "Word"
        screen._focus.area = FocusArea.CLEAR
        with patch.object(screen, "_get_active_result_rows", return_value=[]):
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.area == "clear"

    def test_enter_on_the_clear_button_clears_and_returns_to_the_box(
        self, screen: SearchScreen
    ) -> None:
        screen._active_mode = "Word"
        screen._focus.area = FocusArea.CLEAR
        clear_button = MagicMock()
        with (
            patch.object(screen, "_get_active_clear_button", return_value=clear_button),
            patch.object(screen, "_clear_clear_focus"),
        ):
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        clear_button.trigger_action.assert_called_once_with(duration=0)
        assert screen._focus.area == "input"


class _Ids(dict):
    """The screen's kv ids, by attribute as by key, as Kivy's are."""

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401
        try:
            return self[name]
        except KeyError as exc:
            raise AttributeError(name) from exc


def _released_into(pressed: list[str]) -> Callable[[Button], None]:
    return lambda button: pressed.append(button.text)


def _word_result_row(title: str, pressed: list[str]) -> BoxLayout:
    """Return a word result row as the screen builds one: the story, then its bubbles button."""
    row = BoxLayout()
    for part in ("title", "speech"):
        button = Button(text=f"{title} {part}")
        button.bind(on_release=_released_into(pressed))
        row.add_widget(button)
    return row


def _notice_row(text: str) -> _SearchResultButton:
    """Return a results list's notice as the app builds it: disabled, its detail label inside.

    The kv rule gives every result button that label; the unit tests load no kv, so
    it is added here.
    """
    row = _SearchResultButton(text=text, disabled=True)
    row.add_widget(Label())
    return row


class TestResultsKeys:
    """The remote on the stories listed: walking them, a story's two parts, and the ways out.

    Over real result rows, so the focus is drawn (and logged) as on screen.
    """

    @pytest.fixture
    def pressed(self) -> list[str]:
        return []

    @pytest.fixture
    def screen(self, pressed: list[str]) -> Iterator[SearchScreen]:
        word_results = BoxLayout(orientation="vertical")
        for title in ("Story A", "Story B", "Story C"):
            word_results.add_widget(_word_result_row(title, pressed))
        tag_results = BoxLayout(orientation="vertical")
        for title in ("Story X", "Story Y"):
            button = Button(text=title)
            button.bind(on_release=_released_into(pressed))
            tag_results.add_widget(button)
        ids = _Ids(
            {f"{mode}_search_input": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_clear_button": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_results_scroll": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {
                "word_results_layout": word_results,
                "tag_title_results_layout": tag_results,
                "title_results_layout": BoxLayout(),
                "word_chips_layout": MagicMock(children=[]),
                "tag_chips_layout": MagicMock(children=[]),
            }
        )
        with _bare_screen(
            ids,
            nav="results",
            _active_mode="Word",
            _nav_on_exit_request=MagicMock(),
            _last_activated_result=None,
            _last_activated_word_sub_focus=RowPart.TITLE,
            _selected_word="",
            _selected_tag="",
            _selected_member="",
            _tag_titles=[],
        ) as bare:
            yield bare

    @staticmethod
    def _key(screen: SearchScreen, key: int) -> bool:
        return screen.handle_key(key)

    def test_down_walks_the_stories_and_stops_at_the_last(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        for expected_idx in (1, 2, 2):
            assert self._key(screen, search_screen.KEY_DOWN) is True
            assert screen._focus.result_index == expected_idx
        assert loguru_sink[-1] == 'Nav focus on Button "Story C title".'

    def test_right_and_left_move_between_a_story_and_its_bubbles(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert self._key(screen, search_screen.KEY_RIGHT) is True
        assert loguru_sink[-1] == 'Nav focus on Button "Story A speech".'
        assert self._key(screen, search_screen.KEY_RIGHT) is False  # nothing further right
        assert self._key(screen, search_screen.KEY_LEFT) is True
        assert (screen._focus.row_part, loguru_sink[-1]) == (
            "title",
            'Nav focus on Button "Story A title".',
        )

    def test_enter_presses_the_focused_part_and_remembers_it(
        self, screen: SearchScreen, pressed: list[str]
    ) -> None:
        self._key(screen, search_screen.KEY_DOWN)
        self._key(screen, search_screen.KEY_RIGHT)
        assert self._key(screen, search_screen.KEY_ENTER) is True
        assert pressed == ["Story B speech"]
        story_b = screen._get_active_result_rows()[1]
        assert screen._last_activated_result in story_b.children
        assert screen._last_activated_word_sub_focus == "speech"

    def test_up_walks_back_then_climbs_to_the_lowest_chip_row(self, screen: SearchScreen) -> None:
        self._key(screen, search_screen.KEY_DOWN)
        assert self._key(screen, search_screen.KEY_UP) is True
        assert screen._focus.result_index == 0
        assert self._key(screen, search_screen.KEY_UP) is True  # off the first story
        assert (screen._focus.area, screen._era_rows["Word"].focused) == ("era", 0)

    def test_left_from_a_story_is_the_word_list_or_else_the_clear_button(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with (
            patch.object(screen, "_get_word_chip_buttons", return_value=[MagicMock()]),
            patch.object(screen, "_nav_back_to_chips") as back,
        ):
            assert self._key(screen, search_screen.KEY_LEFT) is True
        back.assert_called_once_with()

        screen._focus.area = FocusArea.RESULTS
        assert self._key(screen, search_screen.KEY_LEFT) is True  # no word list
        assert screen._focus.area == "clear"
        assert loguru_sink[-1].startswith("Nav focus on MagicMock")  # the clear button's fill

    def test_tab_is_the_box_escape_leaves_and_other_keys_pass(self, screen: SearchScreen) -> None:
        assert self._key(screen, search_screen.KEY_TAB) is True
        assert screen._focus.area == "input"
        assert screen.ids.word_search_input.focus is True

        screen._focus.area = FocusArea.RESULTS
        assert self._key(screen, ord("a")) is False
        assert self._key(screen, KEY_ESCAPE) is True
        assert (screen._focus.area, screen.ids.word_search_input.focus) == ("input", False)
        screen._nav_on_exit_request.assert_called_once_with()

    def test_a_tag_story_has_no_bubbles_and_left_is_the_tag_list(
        self, screen: SearchScreen, pressed: list[str]
    ) -> None:
        screen._active_mode = "Tag"
        assert self._key(screen, search_screen.KEY_RIGHT) is False
        assert self._key(screen, search_screen.KEY_ENTER) is True
        assert pressed == ["Story X"]
        with (
            patch.object(screen, "_get_tag_chip_buttons", return_value=[MagicMock()]),
            patch.object(screen, "_nav_back_to_chips") as back,
        ):
            assert self._key(screen, search_screen.KEY_LEFT) is True
        back.assert_called_once_with()

    def test_coming_back_lands_on_the_last_story_pressed_and_its_part(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._focus.active = False
        story_c = screen._get_active_result_rows()[2]
        screen._last_activated_result = story_c.children[0]  # its speech button
        screen._last_activated_word_sub_focus = RowPart.SPEECH
        exit_request = MagicMock()
        screen.enter_nav_focus_at_last_result(exit_request)
        assert (screen._focus.area, screen._focus.result_index) == ("results", 2)
        assert screen._focus.row_part == "speech"
        assert screen._nav_on_exit_request is exit_request
        assert loguru_sink[-1] == log_markers.SEARCH_ENTERED_NAV_AT_LAST_RESULT

        screen._last_activated_result = None  # none pressed: the box
        screen.enter_nav_focus_at_last_result(exit_request)
        assert screen._focus.area == "input"
        assert screen.ids.word_search_input.focus is True

    def test_down_from_the_box_is_the_first_story(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert (screen._focus.area, screen._focus.result_index) == ("results", 0)

    def test_down_from_the_box_with_no_stories_is_the_era(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.INPUT
        screen.ids["word_results_layout"].clear_widgets()
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "era"
        assert screen._era_rows["Word"].focused is not None

    def test_down_from_an_empty_title_box_stays_in_it(self, screen: SearchScreen) -> None:
        """Not onto the empty list, where no ring is drawn and only Left or Escape get out."""
        screen._active_mode = "Title"
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "input"
        assert screen.ids.title_search_input.focus is True

    @pytest.mark.parametrize("mode", ["Word", "Tag"], ids=["a_list_built_since", "another_mode"])
    def test_coming_back_to_a_list_without_the_story_pressed_lands_on_the_box(
        self, screen: SearchScreen, mode: str
    ) -> None:
        """An index into a new search's list, or another mode's, would land on another story."""
        screen._focus.active = False
        screen._last_activated_result = Button(text="Story B, as listed before")  # not listed now
        if mode == "Tag":
            screen._last_activated_result = screen._get_active_result_rows()[1]  # a Word row
            screen._active_mode = "Tag"
        screen.enter_nav_focus_at_last_result(MagicMock())
        assert screen._focus.area == "input"

    def test_entering_and_leaving_the_screen_by_remote(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._focus.active = False
        screen.enter_nav_focus(MagicMock())
        assert (screen._focus.active, screen._focus.area) == (True, "input")
        assert log_markers.SEARCH_ENTERED_NAV in loguru_sink
        screen._focus.area = FocusArea.RESULTS
        screen.exit_nav_focus()
        assert (screen._focus.active, screen._focus.area) == (False, "input")
        assert loguru_sink[-1] == log_markers.SEARCH_EXITED_NAV


class TestOtherNavKeys:
    """The clear button, the list's Tab and Right, the box's Right and Escape, the picked row."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        rows = BoxLayout(orientation="vertical")
        rows.add_widget(_word_result_row("Story A", []))
        ids = _Ids(
            {f"{mode}_search_input": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_clear_button": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_results_scroll": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {
                "word_results_layout": rows,
                "tag_title_results_layout": BoxLayout(),
                "title_results_layout": BoxLayout(),
                "word_chips_layout": MagicMock(children=[]),
                "tag_chips_layout": MagicMock(children=[]),
            }
        )
        with _bare_screen(
            ids,
            nav="clear",
            _active_mode="Word",
            _nav_on_exit_request=MagicMock(),
            _selected_word="",
            _tag_titles=[],
        ) as bare:
            yield bare

    def test_the_clear_button_s_keys(self, screen: SearchScreen) -> None:
        clear_button = screen.ids.word_clear_button
        assert screen.handle_key(search_screen.KEY_RIGHT) is True  # on to the stories
        assert screen._focus.area == "results"

        screen._focus.area = FocusArea.CLEAR
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        clear_button.trigger_action.assert_called_once_with(duration=0)
        assert screen._focus.area == "input"

        screen._focus.area = FocusArea.CLEAR
        assert screen.handle_key(search_screen.KEY_LEFT) is True
        assert (screen._focus.area, screen.ids.word_search_input.focus) == ("input", True)

        screen._focus.area = FocusArea.CLEAR
        assert screen.handle_key(ord("a")) is False
        with patch.object(screen, "_nav_escape") as escape:
            assert screen.handle_key(KEY_ESCAPE) is True
        escape.assert_called_once_with()

    def test_right_from_the_clear_button_stays_with_no_stories(self, screen: SearchScreen) -> None:
        screen.ids.word_results_layout.clear_widgets()
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.area == "clear"

    def test_tab_from_the_list_is_the_stories_and_right_the_top_chip_row(
        self, screen: SearchScreen
    ) -> None:
        screen._focus.area = FocusArea.TAGS
        with (
            patch.object(screen, "_get_active_chip_buttons", return_value=[]),
            patch.object(screen, "_handle_list_row_key", return_value=False),
        ):
            assert screen.handle_key(search_screen.KEY_TAB) is True
            assert screen._focus.area == "results"
            screen._focus.area = FocusArea.TAGS
            assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert (screen._focus.area, screen._era_rows["Word"].focused) == ("era", 0)

    def test_right_in_the_box_is_the_clear_button_only_at_the_text_s_end(
        self, screen: SearchScreen
    ) -> None:
        box = screen.ids.word_search_input
        box.text = "gold"
        box.cursor_index.return_value = 2
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(search_screen.KEY_RIGHT) is False  # the box moves its cursor
        box.cursor_index.return_value = 4
        assert screen.handle_key(search_screen.KEY_RIGHT) is True
        assert screen._focus.area == "clear"

    def test_escape_in_the_box_leaves_the_screen(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(KEY_ESCAPE) is True
        screen._nav_on_exit_request.assert_called_once_with()

    @pytest.mark.parametrize(
        ("titles", "basket", "box_query", "area"),
        [
            (["Story A"], False, "", "results"),  # their first story
            ([], True, "", "basket"),  # none listed, but tags picked
            ([], False, "scrooge +", "tags"),  # could not combine: its chip, with the notice
            ([], False, "", "input"),  # nothing at all: the box
        ],
        ids=["stories", "picked", "notice", "box"],
    )
    def test_after_combining_tags_the_focus_goes_to_what_they_left(
        self,
        screen: SearchScreen,
        titles: list[str],
        *,
        basket: bool,
        box_query: str,
        area: str,
    ) -> None:
        screen._active_mode = "Tag"
        screen._tag_titles = titles
        screen._tag_box_query = box_query
        if basket:
            screen._tag_basket.toggle("Scrooge")
            screen._show_tag_basket()
        with patch.object(screen, "_draw_chip_focus"):
            screen._focus_after_tag_query()
        assert screen._focus.area == area

    @pytest.mark.parametrize(
        ("chips", "area"), [(True, "tags"), (False, "results")], ids=["list", "no-list"]
    )
    def test_down_from_the_picked_words_is_the_list_or_else_the_stories(
        self, screen: SearchScreen, *, chips: bool, area: str
    ) -> None:
        with (
            patch.object(screen, "_run_word_query"),
            patch.object(
                screen, "_get_word_chip_buttons", return_value=[MagicMock()] if chips else []
            ),
            patch.object(screen, "_draw_chip_focus"),
        ):
            screen._toggle_basket_word("gold")
            screen._nav_enter_basket()
            assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == area
        assert screen._basket_row.focused is None

    def test_up_from_the_picked_words_is_the_box_and_escape_leaves(
        self, screen: SearchScreen
    ) -> None:
        with patch.object(screen, "_run_word_query"):
            screen._toggle_basket_word("gold")
        screen._nav_enter_basket()
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"
        screen._nav_enter_basket()
        with patch.object(screen, "_nav_escape") as escape:
            assert screen.handle_key(KEY_ESCAPE) is True
        escape.assert_called_once_with()


class TestBackgroundAndGoto:
    """The panel's background follows the stories listed; its arrow goes to the one shown."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with patch.object(SearchScreen, "ids", MagicMock()):
            bare = _make_bare_screen()
            bare._search_result_titles = []
            bare._image_change_event = None
            bare._current_image_info = None
            bare.on_search_results_title_changed = MagicMock()
            bare.on_goto_background_title_func = MagicMock()
            bare.on_goto_title_with_page = MagicMock()
            bare.on_bubble_title_shown = MagicMock()
            bare._popup_nav = MagicMock(is_pressing_bubble=False)
            bare._selected_result_buttons = {}
            yield bare

    def test_the_background_cycles_through_the_stories_listed(self, screen: SearchScreen) -> None:
        with patch.object(search_screen.Clock, "schedule_interval") as every:
            screen._update_background_from_results(SearchScreenMode.TITLE, [PIRATE_GOLD, HELMET])
        assert screen.on_search_results_title_changed.call_args.args[0] in (PIRATE_GOLD, HELMET)
        every.assert_called_once()
        screen._next_background_image()
        assert screen.on_search_results_title_changed.call_count == 2  # noqa: PLR2004
        screen._cancel_image_change_event()
        every.return_value.cancel.assert_called_once_with()
        assert screen._image_change_event is None

    def test_no_stories_or_no_listener_changes_no_background(self, screen: SearchScreen) -> None:
        screen._update_background_from_results(SearchScreenMode.TITLE, [])
        screen._next_background_image()
        screen.on_search_results_title_changed.assert_not_called()

    def _rotating(
        self, screen: SearchScreen, mode: SearchScreenMode = SearchScreenMode.TITLE
    ) -> MagicMock:
        """Start the background rotating through two stories `mode` lists; return its timer."""
        screen._active_mode = mode
        with patch.object(search_screen.Clock, "schedule_interval") as every:
            screen._update_background_from_results(mode, [PIRATE_GOLD, HELMET])
        screen.on_search_results_title_changed.reset_mock()
        return every.return_value

    def _assert_stopped(self, screen: SearchScreen, timer: MagicMock) -> None:
        timer.cancel.assert_called_once_with()
        assert screen._image_change_event is None
        screen._next_background_image()  # a tick already queued
        screen.on_search_results_title_changed.assert_not_called()

    def test_a_search_that_finds_nothing_stops_the_rotation(self, screen: SearchScreen) -> None:
        timer = self._rotating(screen)
        screen._update_background_from_results(SearchScreenMode.TITLE, [])
        self._assert_stopped(screen, timer)

    def test_a_title_box_cut_to_one_letter_stops_the_rotation(self, screen: SearchScreen) -> None:
        timer = self._rotating(screen)
        screen.on_title_search_text("d")
        self._assert_stopped(screen, timer)

    def test_a_word_search_that_finds_nothing_stops_the_rotation(
        self, screen: SearchScreen
    ) -> None:
        timer = self._rotating(screen, SearchScreenMode.WORD)
        with (
            patch.object(screen, "_show_result_filters"),
            patch.object(screen, "_build_word_results", return_value=[]),
            patch.object(screen, "_populate_word_results_layout"),
        ):
            screen._list_word_stories({}, "zzz")
        self._assert_stopped(screen, timer)

    def test_a_tag_list_cleared_stops_the_rotation(self, screen: SearchScreen) -> None:
        timer = self._rotating(screen, SearchScreenMode.TAG)
        screen._clear_tag_title_results()
        self._assert_stopped(screen, timer)

    def test_a_hidden_mode_s_list_leaves_the_rotation_alone(self, screen: SearchScreen) -> None:
        """Both searches list again when the era changes; only the one on screen is shown."""
        timer = self._rotating(screen, SearchScreenMode.TAG)
        with patch.object(search_screen.Clock, "schedule_interval") as every:
            screen._update_background_from_results(SearchScreenMode.WORD, [])
            screen._update_background_from_results(
                SearchScreenMode.WORD, [Titles.LOST_IN_THE_ANDES]
            )
        timer.cancel.assert_not_called()
        every.assert_not_called()
        assert screen._search_result_titles == [PIRATE_GOLD, HELMET]

    def test_a_mode_shown_rotates_through_its_own_stories(self, screen: SearchScreen) -> None:
        timer = self._rotating(screen, SearchScreenMode.TAG)
        screen._update_background_from_results(SearchScreenMode.WORD, [Titles.LOST_IN_THE_ANDES])
        with (
            patch.object(SearchScreen, "_refresh_tag_scope"),
            patch.object(search_screen.Clock, "schedule_interval") as every,
        ):
            screen.set_mode("Word")
        timer.cancel.assert_called_once_with()
        every.assert_called_once()
        screen.on_search_results_title_changed.assert_called_once_with(Titles.LOST_IN_THE_ANDES)
        screen.on_search_results_title_changed.reset_mock()

        assert screen.shows_listed_stories()  # so a render leaves the picture alone

        screen.set_mode("Title")  # nothing listed there: the rotation stops
        self._assert_stopped(screen, every.return_value)
        assert not screen.shows_listed_stories()

    def test_a_story_the_app_has_no_title_for_is_not_listed(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        """A search index older than a title's renaming: its row opened nothing, unsaid."""
        helmet = ENUM_TO_STR_TITLE[HELMET]
        with (
            patch.object(screen, "_show_result_filters"),
            patch.object(screen, "_populate_word_results_layout"),
            patch.object(search_screen.Clock, "schedule_interval"),
        ):
            screen._list_word_stories(_found("A Title Since Renamed", helmet), "gold")
        assert [row.title_str for row in screen._word_search_results] == [helmet]
        assert screen._listed_titles[SearchScreenMode.WORD] == [HELMET]
        assert 'No title "A Title Since Renamed" for the search "gold".' in loguru_sink

    def test_only_stories_the_app_has_no_title_for_is_no_results(
        self, screen: SearchScreen
    ) -> None:
        with (
            patch.object(screen, "_show_result_filters"),
            patch.object(screen, "_populate_word_results_layout"),
            patch.object(search_screen, "_SearchResultButton") as button,
        ):
            screen._list_word_stories(_found("A Title Since Renamed"), "gold")
        button.assert_called_once_with(text='No results for "gold"', disabled=True)

    def test_the_rotation_goes_on_when_the_screen_is_shown_again(
        self, screen: SearchScreen
    ) -> None:
        """From the image it has: a story opened and left is not a new search."""
        timer = self._rotating(screen)
        screen.on_is_visible(screen, value=False)
        timer.cancel.assert_called_once_with()

        with patch.object(search_screen.Clock, "schedule_interval") as every:
            screen.on_is_visible(screen, value=True)
        every.assert_called_once()
        screen.on_search_results_title_changed.assert_not_called()
        screen._next_background_image()
        assert screen.on_search_results_title_changed.call_args.args[0] in (PIRATE_GOLD, HELMET)

    def test_a_screen_shown_with_nothing_listed_starts_no_rotation(
        self, screen: SearchScreen
    ) -> None:
        with patch.object(search_screen.Clock, "schedule_interval") as every:
            screen.on_is_visible(screen, value=True)
        every.assert_not_called()

    def test_the_arrow_goes_to_the_story_the_background_shows(self, screen: SearchScreen) -> None:
        screen.on_goto_background_title()  # none shown yet
        screen.on_goto_background_title_func.assert_not_called()
        info = ImageInfo(from_title=HELMET, filename=None)
        screen.set_background_image(info)
        assert screen.current_title_str == ENUM_TO_STR_TITLE[HELMET]
        screen.on_goto_background_title()
        screen.on_goto_background_title_func.assert_called_once_with(info)

    def test_the_background_caption_is_the_titles_display_form(self, screen: SearchScreen) -> None:
        screen.set_background_image(ImageInfo(from_title=Titles.VICTORY_GARDEN_THE, filename=None))
        assert screen.current_title_str == "(The Victory Garden)"
        screen.set_background_image(ImageInfo(from_title=None, filename=None))
        assert screen.current_title_str == ""

    def test_the_selector_s_stand_in_has_no_caption_and_nowhere_to_go(
        self, screen: SearchScreen
    ) -> None:
        screen.set_background_image(ImageInfo(from_title=HELMET, filename=None))
        stand_in = ImageInfo(from_title=Titles.GOOD_NEIGHBORS, filename=None, is_fallback=True)

        screen.set_background_image(stand_in)

        assert screen.current_title_str == ""
        screen.on_goto_background_title()
        screen.on_goto_background_title_func.assert_not_called()

    def test_a_word_result_goes_to_its_story_at_its_page(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        goto = cast("MagicMock", screen.on_goto_title_with_page)
        row = _SearchResultButton(text="The Golden Helmet, 3-5,12")
        screen._on_word_result_row_released(
            row, ENUM_TO_STR_TITLE[HELMET], "3", ["3", "4", "5", "12"]
        )
        assert row.selected
        # Every page the row lists goes too, for the title view to step through.
        goto.assert_called_once_with(
            ImageInfo(from_title=HELMET, filename=None), "3", ("3", "4", "5", "12")
        )
        assert loguru_sink[-1] == log_markers.WORD_RESULT_OPENED.format(
            title=ENUM_TO_STR_TITLE[HELMET], page="3"
        )

    def test_a_word_results_rows_hand_on_every_page_they_list(self, screen: SearchScreen) -> None:
        pages = {f"fanta-{p}": MagicMock(comic_page=p) for p in ("3", "4", "12")}
        title = ENUM_TO_STR_TITLE[HELMET]
        screen._word_search_results = [
            (title, "3", f"{title}, 3-4,12", MagicMock(fanta_pages=pages))
        ]
        layout = BoxLayout()
        with patch.object(screen, "_on_word_result_row_released") as released:
            screen._populate_word_results_layout(layout)
            (row,) = layout.children
            title_btn = next(c for c in row.children if isinstance(c, _SearchResultButton))
            title_btn.dispatch("on_release")
        released.assert_called_once_with(title_btn, title, "3", ("3", "4", "12"))

    def test_a_one_pagers_row_hands_on_no_page_to_step_through(self, screen: SearchScreen) -> None:
        """The page its bubbles are stored with is its page in the issue: none of its own."""
        title = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]
        pages = {"112": MagicMock(comic_page="112")}
        screen._word_search_results = [(title, "", title, MagicMock(fanta_pages=pages))]
        layout = BoxLayout()
        with patch.object(screen, "_on_word_result_row_released") as released:
            screen._populate_word_results_layout(layout)
            (row,) = layout.children
            title_btn = next(c for c in row.children if isinstance(c, _SearchResultButton))
            title_btn.dispatch("on_release")
        released.assert_called_once_with(title_btn, title, "", ())

    def test_a_one_pagers_row_opens_it_at_no_page_and_says_so(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        goto = cast("MagicMock", screen.on_goto_title_with_page)
        title = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]
        screen._on_word_result_row_released(_SearchResultButton(text=title), title, "", ())
        goto.assert_called_once_with(
            ImageInfo(from_title=Titles.NEST_EGG_COLLECTOR, filename=None), "", ()
        )
        assert loguru_sink[-1] == f'Word search: navigating to "{title}", page none.'

    def test_a_one_pagers_bubbles_keep_no_pages_for_a_press_to_offer(
        self, screen: SearchScreen
    ) -> None:
        screen._selected_word = "money"
        screen._speech_bubble_popup = MagicMock()
        screen._font_manager = MagicMock()
        screen._bubble_title_pages = ("3", "7")  # an earlier story's
        title = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]
        info = MagicMock(fanta_pages={"112": MagicMock(comic_page="112")})
        with patch.object(search_screen, "show_speech_bubbles_popup") as show:
            screen._show_word_speech_bubbles(title, info)
        assert show.call_args.args[1:4] == (title, "money", info)
        assert screen._bubble_title_pages == ()

    def test_a_one_pagers_bubble_pressed_goes_to_it_at_no_page_and_says_so(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._speech_bubble_popup = MagicMock()
        screen._bubble_title_pages = ()
        title = ENUM_TO_STR_TITLE[Titles.NEST_EGG_COLLECTOR]
        with (
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
            patch.object(screen, "_goto_title_with_page") as goto,
        ):
            screen._handle_bubble_title_press(title, "")
        goto.assert_called_once_with(title, "", ())
        assert f'Word search bubble press: "{title}" page none.' in loguru_sink

    def test_a_title_result_with_no_listener_is_only_logged(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen.on_goto_title = None
        screen._on_result_goto_title(ENUM_TO_STR_TITLE[HELMET])
        assert log_markers.SEARCH_SELECTED_TITLE.format(title=ENUM_TO_STR_TITLE[HELMET]) in (
            loguru_sink
        )

    def test_a_word_result_with_no_listener_goes_nowhere(self, screen: SearchScreen) -> None:
        screen.on_goto_title_with_page = None
        assert not screen._goto_title_with_page(ENUM_TO_STR_TITLE[HELMET], "3")  # nothing to call

    def test_a_title_no_story_has_goes_nowhere(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert not screen._goto_title_with_page("No Such Story", "3")
        cast("MagicMock", screen.on_goto_title_with_page).assert_not_called()
        assert 'No title "No Such Story" to go to.' in loguru_sink

    def test_a_bubble_pressed_closes_its_popup_and_goes_to_its_page(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._speech_bubble_popup = MagicMock()
        screen._bubble_title_pages = ("3", "7", "8")  # the row's pages, the popup's title's
        title = ENUM_TO_STR_TITLE[HELMET]
        with (
            patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once),
            patch.object(screen, "_goto_title_with_page") as goto,
        ):
            screen._handle_bubble_title_press(title, "3")
        screen._speech_bubble_popup.dismiss.assert_called_once_with()
        goto.assert_called_once_with(title, "3", ("3", "7", "8"))  # every page, not just the one
        assert log_markers.WORD_BUBBLE_PRESS.format(title=title, page="3") in loguru_sink

    @pytest.mark.parametrize("shown", [True, False])
    def test_a_bubbles_comic_is_opened_only_with_its_story_on_the_title_view(
        self, screen: SearchScreen, shown: bool
    ) -> None:
        """Not shown (an article, read in its place), the comic would be the last title's."""
        screen._speech_bubble_popup = MagicMock()
        screen._bubble_title_pages = ("3",)
        cast("MagicMock", screen.on_goto_title_with_page).return_value = shown
        with patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once):
            screen._handle_bubble_title_press(ENUM_TO_STR_TITLE[HELMET], "3")
        assert cast("MagicMock", screen.on_bubble_title_shown).call_count == int(shown)

    @pytest.mark.parametrize("by_keyboard", [True, False])
    def test_how_a_bubble_was_pressed_is_read_at_the_press(
        self, screen: SearchScreen, by_keyboard: bool
    ) -> None:
        """The story is gone to a moment later, with Enter's press over by then."""
        screen._speech_bubble_popup = MagicMock()
        screen._popup_nav = MagicMock(is_pressing_bubble=by_keyboard)
        screen._bubble_title_pages = ("3",)
        with patch.object(search_screen.Clock, "schedule_once") as schedule:
            screen._handle_bubble_title_press(ENUM_TO_STR_TITLE[HELMET], "3")
        screen._popup_nav.is_pressing_bubble = not by_keyboard
        schedule.call_args.args[0](0)
        cast("MagicMock", screen.on_bubble_title_shown).assert_called_once_with(
            keyboard_initiated=by_keyboard
        )

    @pytest.mark.parametrize("shown", [True, False])
    @pytest.mark.parametrize("by_key", [True, False])
    @pytest.mark.parametrize("word_row", [True, False])
    def test_only_a_clicked_row_whose_story_is_shown_gives_up_the_keys(
        self, screen: SearchScreen, word_row: bool, by_key: bool, shown: bool
    ) -> None:
        """Enter's keys go on to the title view; an article is read in its place."""
        title = ENUM_TO_STR_TITLE[HELMET]
        screen.on_goto_title = MagicMock(return_value=shown)
        cast("MagicMock", screen.on_goto_title_with_page).return_value = shown
        clicked = screen.on_clicked_away = MagicMock()

        def press(*, duration: float = 0) -> None:
            assert duration == 0  # over on return, while the screen still knows whose it is
            if word_row:
                screen._on_word_title_selected(title, "3", ("3",))
            else:
                screen._on_result_goto_title(title)

        if by_key:
            row = MagicMock(disabled=False)
            row.trigger_action.side_effect = press
            with (
                patch.object(screen, "_get_active_result_rows", return_value=[row]),
                patch.object(screen, "_get_focused_result_widget", return_value=row),
            ):
                assert screen._handle_results_key(search_screen.KEY_ENTER) is True
        else:
            press()
        assert clicked.call_count == int(shown and not by_key)
        assert screen._pressing_row_by_key is False

    def test_a_row_picked_opens_no_comic(self, screen: SearchScreen) -> None:
        """A row may list several pages: the title view is where one is chosen."""
        title = ENUM_TO_STR_TITLE[HELMET]
        screen._on_word_result_row_released(_SearchResultButton(text=title), title, "3", ("3",))
        cast("MagicMock", screen.on_goto_title_with_page).assert_called_once()
        cast("MagicMock", screen.on_bubble_title_shown).assert_not_called()

    def test_the_title_info_setting_shows_or_hides_the_title(self, screen: SearchScreen) -> None:
        screen._reader_settings = MagicMock(show_fun_view_title_info=False)
        screen._on_change_show_current_title()
        assert screen.show_current_title is False
        screen._reader_settings.show_fun_view_title_info = True
        screen._on_change_show_current_title()
        assert screen.show_current_title is True


class TestCombinedTagsListingNothing:
    """Picked tags no story has together say so, in the era or not; a new era relists them."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            nav="tags",
            _active_mode="Tag",
            _search=MagicMock(),
            _tag_titles=[],
            on_search_results_title_changed=None,
            _selected_tag="",
            _selected_member="",
            _current_tag=None,
            _selected_word="",
            _word_search_results=[],
        ) as bare:
            bare._search.titles_for_tag_selection.return_value = []
            bare._search.get_title_display_strings.side_effect = lambda ts: [t.name for t in ts]
            bare._search.resolve_tag.side_effect = lambda name: (
                SimpleNamespace(value=name.title()),
                [],
            )
            bare.ids.tag_chips_layout.children = [_tag_stack("Scrooge", "Gyro")]
            yield bare

    @staticmethod
    def _last_row_text(screen: SearchScreen) -> str:
        added = screen.ids.tag_title_results_layout.add_widget.call_args_list
        return added[-1].args[0].text

    def test_no_story_with_all_of_them_says_so(self, screen: SearchScreen) -> None:
        screen._toggle_tag_basket("Scrooge")
        assert self._last_row_text(screen) == "No story has these tags"

    def test_none_in_the_era_says_which_era(self, screen: SearchScreen) -> None:
        press(cast("MagicMock", screen._era_rows["Tag"].chips[1]))  # 1942-46
        screen._toggle_tag_basket("Scrooge")
        assert self._last_row_text(screen) == "None in 1942-46"

    def test_a_new_era_lists_the_picked_tags_stories_again(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._search.titles_for_tag_selection.return_value = [PIRATE_GOLD, HELMET]
        screen._toggle_tag_basket("Scrooge")
        assert screen._tag_titles == [PIRATE_GOLD.name, HELMET.name]

        press(cast("MagicMock", screen._era_rows["Tag"].chips[2]))  # 1951-54

        assert screen._tag_titles == [HELMET.name]
        assert loguru_sink[-1] == log_markers.TAG_COMBINED_RESULTS.format(tags="Scrooge", count=1)


class TestBeforeTheLayoutIsBuilt:
    """Until the kv layout gives the screen its lists, they read as empty, not as errors."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with patch.object(SearchScreen, "ids", _Ids()):
            yield _make_bare_screen()

    def test_every_list_reads_empty(self, screen: SearchScreen) -> None:
        assert screen._tag_rows() == []
        assert screen._word_rows() == []
        assert screen._get_main_tag_chip_buttons() == []
        assert screen._get_member_chip_buttons() == []
        assert screen._get_tag_chip_buttons() == []
        assert screen._get_word_chip_buttons() == []


class TestPanelRowsOutsideTheListSearches:
    def test_the_title_search_has_no_panel_rows(self) -> None:
        with patch.object(SearchScreen, "ids", MagicMock()):
            screen = _make_bare_screen()
        screen._active_mode = "Title"
        assert screen._panel_rows() == []


class TestEmptiedBasketWithNoList:
    """Taking the last picked word out, with no word list to go to, puts the keyboard in the box."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        ids = _Ids(
            {f"{mode}_search_input": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_clear_button": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_results_scroll": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {
                "word_results_layout": BoxLayout(),
                "tag_title_results_layout": BoxLayout(),
                "title_results_layout": BoxLayout(),
                "word_chips_layout": MagicMock(children=[]),
                "tag_chips_layout": MagicMock(children=[]),
            }
        )
        with _bare_screen(
            ids,
            nav="basket",
            _active_mode="Word",
            _search=MagicMock(),
            _selected_word="",
            _word_search_results=[],
        ) as bare:
            bare._search.run_word_query.return_value = WordQueryResult(
                title_dict=_found("Story A"), hit_counts={"Story A": 1}
            )
            yield bare

    def test_the_keyboard_goes_to_the_search_box(self, screen: SearchScreen) -> None:
        screen._toggle_basket_word("gold")
        screen._nav_enter_basket()
        screen.handle_key(search_screen.KEY_RIGHT)  # onto the word's chip
        screen.handle_key(search_screen.KEY_ENTER)  # takes it out

        assert screen._word_basket.words == []
        assert screen._focus.area == "input"
        assert screen.ids.word_search_input.focus is True

    def test_a_key_the_picked_row_does_not_take_is_left_to_the_host(
        self, screen: SearchScreen
    ) -> None:
        screen._toggle_basket_word("gold")
        screen._nav_enter_basket()
        assert screen.handle_key(ord("a")) is False
        assert screen._focus.area == "basket"


class TestSaidByChipEdges:
    """The speaker chip keeps the keyboard as it changes, and a list that cannot open is quiet."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        with _bare_screen(
            None,
            patch.object(SaidByFilter, "story_counts", return_value=_SPEAKER_COUNTS),
            patch.object(SearchScreen, "_rerun_word_results"),
            nav="speakers",
            _active_mode="Word",
            _selected_word="money",
        ) as bare:
            bare._said_by.row = ChipRow(MagicMock(), _live_chip, bare._said_by._on_chip_pressed)
            _offer_speakers(bare, "Donald")
            bare._said_by.row.enter_focus()
            yield bare

    def test_the_chip_keeps_the_keyboard_when_its_speaker_changes(
        self, screen: SearchScreen
    ) -> None:
        screen._said_by.speaker = "Scrooge"
        screen._said_by.show()
        assert _said_by_chip(screen).text == "Said by: Scrooge"
        assert screen._said_by.row.focused == 0

    def test_a_list_that_cannot_open_logs_nothing_and_keeps_the_chip(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        with patch.object(search_said_by, "open_dropdown", return_value=False):
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert not any(line.startswith("Word search: speaker list opened") for line in loguru_sink)
        assert screen._focus.area == "speakers"
        assert screen._said_by.row.focused == 0


class TestNavEdges:
    """The keys' edges: nothing to focus, a key no area takes, and the box's Enter."""

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        rows = BoxLayout(orientation="vertical")
        ids = _Ids(
            {f"{mode}_search_input": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_clear_button": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_results_scroll": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {
                "word_results_layout": rows,
                "tag_title_results_layout": BoxLayout(),
                "title_results_layout": BoxLayout(),
                "word_chips_layout": MagicMock(children=[]),
                "tag_chips_layout": MagicMock(children=[]),
            }
        )
        with _bare_screen(
            ids,
            nav="input",
            _active_mode="Word",
            _nav_on_exit_request=MagicMock(),
            _selected_word="",
            _tag_titles=[],
        ) as bare:
            yield bare

    @pytest.mark.parametrize("stray", [None, Button()], ids=["no widget", "a widget not listed"])
    def test_a_focus_the_list_does_not_hold_is_not_drawn(
        self, screen: SearchScreen, stray: Button | None
    ) -> None:
        screen.ids.word_results_layout.add_widget(_word_result_row("Story A", []))
        screen._focus.area = FocusArea.RESULTS
        with (
            patch.object(screen, "_get_focused_result_widget", return_value=stray),
            patch.object(search_screen, "update_focus_in_list") as draw,
        ):
            screen._draw_result_focus()
        draw.assert_not_called()

    def test_escape_in_the_box_with_nowhere_to_return_leaves_the_box(
        self, screen: SearchScreen
    ) -> None:
        screen._nav_on_exit_request = None
        with patch.object(screen, "_blur_all_inputs") as blur:
            assert screen.handle_key(KEY_ESCAPE) is True
        blur.assert_called_once_with()

    def test_enter_on_an_empty_results_list_picks_nothing(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.RESULTS
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert getattr(screen, "_last_activated_result", None) is None

    def test_up_from_the_first_title_result_is_the_box(self, screen: SearchScreen) -> None:
        """With no chip rows above its stories, Up there did nothing: only Left or Escape left."""
        screen._active_mode = "Title"
        screen._focus.area = FocusArea.RESULTS
        with patch.object(screen, "_focus_active_input") as focus_box:
            assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.area == "input"
        focus_box.assert_called_once_with()

    def test_up_from_a_lower_title_result_is_the_one_above(self, screen: SearchScreen) -> None:
        screen._active_mode = "Title"
        screen._focus.area = FocusArea.RESULTS
        screen._focus.result_index = 1
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen._focus.result_index) == ("results", 0)

    def test_leaving_and_escape_clear_the_same_rings(self, screen: SearchScreen) -> None:
        """Two lists of rings to clear could drift: a row in one left a stale ring."""
        screen._nav_on_exit_request = None
        with patch.object(screen, "_clear_all_nav_focus") as clear:
            screen.exit_nav_focus()
            screen._focus.active = True
            screen._nav_escape()
        assert clear.call_count == 2  # noqa: PLR2004

    def test_escape_from_the_results_with_nowhere_to_return_goes_to_the_box(
        self, screen: SearchScreen
    ) -> None:
        screen._nav_on_exit_request = None
        screen._focus.area = FocusArea.RESULTS
        assert screen.handle_key(KEY_ESCAPE) is True
        assert screen._focus.area == "input"

    def test_no_key_is_taken_while_the_screen_is_not_navigating(self, screen: SearchScreen) -> None:
        screen._focus.active = False
        assert screen.handle_key(search_screen.KEY_DOWN) is False

    def test_enter_in_the_box_runs_the_search(self, screen: SearchScreen) -> None:
        with patch.object(screen, "on_search_input_enter") as run:
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        run.assert_called_once_with()

    def test_a_typing_key_in_the_box_is_left_to_the_box(self, screen: SearchScreen) -> None:
        assert screen.handle_key(ord("a")) is False

    def test_on_an_empty_list_escape_leaves_and_other_keys_are_not_taken(
        self, screen: SearchScreen
    ) -> None:
        screen._focus.area = FocusArea.TAGS
        assert screen.handle_key(ord("a")) is False
        assert screen.handle_key(search_screen.KEY_ENTER) is True  # nothing to pick
        assert screen._focus.area == "tags"
        assert screen.handle_key(KEY_ESCAPE) is True
        assert screen._focus.area == "input"
        cast("MagicMock", screen._nav_on_exit_request).assert_called_once_with()

    def test_with_nothing_listed_nothing_takes_the_focus(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.TAGS
        screen._focus.chip_index = 3
        screen._focus_selected_or_first_chip()
        screen._draw_chip_focus()
        screen._focus_first_result_row()
        screen._draw_result_focus()
        assert (screen._focus.area, screen._focus.chip_index) == ("tags", 3)
        assert screen._get_focused_result_widget([]) is None

    def test_a_notice_row_among_word_results_takes_the_focus_whole(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        rows = screen.ids.word_results_layout
        rows.add_widget(_word_result_row("Story A", []))
        rows.add_widget(_notice_row("None in 1942-46"))
        screen._focus.area = FocusArea.RESULTS
        screen._focus.result_index = 1

        screen._draw_result_focus()

        assert loguru_sink[-1] == 'Nav focus on _SearchResultButton "None in 1942-46".'

    def test_enter_on_a_notice_row_opens_nothing(self, screen: SearchScreen) -> None:
        """The ring is on the row, not on its detail label, which no key can press."""
        notice = _notice_row('No results for "gold"')
        screen.ids.word_results_layout.add_widget(notice)
        screen._focus.area = FocusArea.RESULTS
        screen._last_activated_result = None

        assert screen._get_focused_result_widget(screen._get_active_result_rows()) is notice
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert screen._last_activated_result is None


class TestTagListKeys:
    """The tag list by remote, over real chip stacks: walking it, groups opened and closed.

    Chemistry is a group whose members hold a subgroup, chemical names; Duckburg a tag.
    """

    MEMBERS: ClassVar[dict[TagGroups, list[Tags | TagGroups]]] = {
        TagGroups.CHEMISTRY: [Tags.DUCKMITE, TagGroups.CHEMICAL_NAMES, Tags.WEEMITE],
        TagGroups.CHEMICAL_NAMES: [Tags.GYRO_GEARLOOSE, Tags.FIRST_DAISY],
    }
    ITEMS: ClassVar[dict[str, Tags | TagGroups]] = {
        "chemistry": TagGroups.CHEMISTRY,
        "duckburg": Tags.DUCKBURG,
    }

    @pytest.fixture
    def screen(self) -> Iterator[SearchScreen]:
        results = BoxLayout(orientation="vertical")
        results.add_widget(Button(text="A Story"))
        ids = _Ids(
            {f"{mode}_search_input": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_clear_button": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {f"{mode}_results_scroll": MagicMock() for mode in ("all", "title", "tag", "word")}
            | {
                "tag_chips_layout": BoxLayout(orientation="vertical"),
                "tag_chips_scroll": MagicMock(),
                "tag_title_results_layout": results,
                "word_results_layout": BoxLayout(),
                "title_results_layout": BoxLayout(),
                "word_chips_layout": MagicMock(children=[]),
            }
        )
        with _bare_screen(
            ids,
            patch.object(SearchScreen, "_show_tag_titles"),
            nav="tags",
            _active_mode="Tag",
            _search=MagicMock(),
            _tag_chip_strings=["chemistry", "Duckburg"],
            _tag_chip_counts={"chemistry": 24, "Duckburg": 5},
            _tag_chip_groups={"chemistry"},
            _selected_tag="",
            _selected_member="",
            _current_tag=None,
            _tag_basket_results=False,
            _nav_on_exit_request=MagicMock(),
        ) as bare:
            bare._search.get_tag_group_members.side_effect = lambda group: self.MEMBERS[group]
            bare._search.get_tag_title_count.return_value = 3
            bare._search.resolve_tag.side_effect = lambda name: (self.ITEMS[name], [])
            bare._rebuild_tag_chips()
            yield bare

    @staticmethod
    def _texts(chips: list[Any]) -> list[str]:
        return [chip.text for chip in chips]

    def test_a_chip_pressed_by_mouse_takes_the_focus_once_the_list_settles(
        self, screen: SearchScreen
    ) -> None:
        """Left where it was, the ring sat on a stale chip and the next key went on from it."""
        screen._focus.active = True
        screen._focus.area = FocusArea.TAGS
        screen._focus.chip_index = 0
        with patch.object(search_screen.Clock, "schedule_once", side_effect=run_at_once):
            screen._on_tag_chip_pressed("Duckburg")
        chips = screen._get_tag_chip_buttons()
        assert chips[screen._focus.chip_index].text == "Duckburg"

    def test_a_chip_pressed_by_the_keys_places_its_own_focus(self, screen: SearchScreen) -> None:
        """The follow is for the mouse: flagged as the keys' own, a press is not followed."""
        screen._focus.active = True
        screen._focus.area = FocusArea.TAGS
        flagged: list[bool] = []
        with patch.object(
            screen,
            "_handle_tags_enter_by_key",
            side_effect=lambda _chips: flagged.append(screen._pressing_chip_by_key),
        ):
            screen._handle_tags_enter(screen._get_tag_chip_buttons())
        assert flagged == [True]
        assert screen._pressing_chip_by_key is False  # cleared after
        screen._pressing_chip_by_key = True
        with patch.object(search_screen.Clock, "schedule_once") as schedule:
            screen._follow_chip_press()
        schedule.assert_not_called()

    def test_the_focused_chip_is_scrolled_into_view(self, screen: SearchScreen) -> None:
        """The list outruns its window: the focus followed the keys off its edge."""
        chips = screen._get_tag_chip_buttons()
        screen._focus.chip_index = 1
        screen._draw_chip_focus()
        screen.ids.tag_chips_scroll.scroll_into_view.assert_called_once_with(chips[1])

    def test_the_open_group_s_members_sit_between_it_and_the_chips_after(
        self, screen: SearchScreen
    ) -> None:
        screen._on_tag_result_selected("chemistry")
        assert self._texts(screen._get_tag_chip_buttons()) == [
            "chemistry",
            "duckmite",
            "chemical names",
            "weemite",
            "Duckburg",
        ]
        assert self._texts(screen._get_main_tag_chip_buttons()) == ["chemistry", "Duckburg"]
        assert self._texts(screen._get_member_chip_buttons()) == [
            "duckmite",
            "chemical names",
            "weemite",
        ]
        [chemistry, *_] = screen._get_tag_chip_buttons()
        assert (chemistry.is_group, chemistry.is_open) == (True, True)

    def test_enter_on_a_group_opens_it_and_picks_its_first_member(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert screen._current_tag is TagGroups.CHEMISTRY
        assert screen._selected_member == "duckmite"
        assert screen._focus.chip_index == 1  # on the first member, once drawn
        assert log_markers.TAG_SELECTED_MEMBER.format(member="duckmite") in loguru_sink

    def test_enter_on_the_open_group_closes_it_and_stays_on_it(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._on_tag_result_selected("chemistry")
        screen._focus.chip_index = 0
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert self._texts(screen._get_tag_chip_buttons()) == ["chemistry", "Duckburg"]
        assert screen._focus.chip_index == 0
        assert loguru_sink[-1] == 'Nav focus on _TagChipButton "chemistry".'
        assert log_markers.TAG_GROUP_CLOSED.format(group="chemistry") in loguru_sink

    def test_enter_on_the_open_group_with_picked_tags_listed_lists_its_own_first(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        """As the mouse does: Enter put the group's stories back, not the picked tags'."""
        screen._on_tag_result_selected("chemistry")
        screen._tag_basket_results = True  # a + since: the picked tags' stories listed
        screen._focus.chip_index = 0
        with patch.object(SearchScreen, "_show_tag_titles") as listed:
            assert screen.handle_key(search_screen.KEY_ENTER) is True
        listed.assert_called_once_with("chemistry")
        assert screen._tag_basket_results is False  # a new search reruns the group's
        assert screen._current_tag is TagGroups.CHEMISTRY  # still open
        assert self._texts(screen._get_member_chip_buttons()) == [
            "duckmite",
            "chemical names",
            "weemite",
        ]
        assert screen._focus.chip_index == 0
        assert loguru_sink[-1] == 'Nav focus on _TagChipButton "chemistry".'
        assert log_markers.TAG_GROUP_CLOSED.format(group="chemistry") not in loguru_sink

        assert screen.handle_key(search_screen.KEY_ENTER) is True  # the next one closes it
        assert self._texts(screen._get_tag_chip_buttons()) == ["chemistry", "Duckburg"]
        assert screen._focus.chip_index == 0
        assert log_markers.TAG_GROUP_CLOSED.format(group="chemistry") in loguru_sink

    def test_enter_on_a_subgroup_opens_it_in_place_and_stays_on_it(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        screen._on_tag_result_selected("chemistry")
        screen._focus.chip_index = 2  # chemical names
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert self._texts(screen._get_tag_chip_buttons()) == [
            "chemistry",
            "duckmite",
            "chemical names",
            "Gyro Gearloose",
            "first Daisy appearance",
            "weemite",
            "Duckburg",
        ]
        assert screen._focus.chip_index == 2  # noqa: PLR2004
        assert loguru_sink[-1] == 'Nav focus on _TagChipButton "chemical names".'

        assert screen.handle_key(search_screen.KEY_ENTER) is True  # and again: closed
        assert "Gyro Gearloose" not in self._texts(screen._get_tag_chip_buttons())
        assert screen._focus.chip_index == 2  # noqa: PLR2004

    def test_enter_on_a_plain_member_lists_it_and_goes_to_its_stories(
        self, screen: SearchScreen
    ) -> None:
        screen._on_tag_result_selected("chemistry")
        screen._focus.chip_index = 3  # weemite
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert screen._selected_member == "weemite"
        assert screen._focus.area == "results"

    def test_enter_on_a_plain_tag_goes_to_its_stories(self, screen: SearchScreen) -> None:
        screen._focus.chip_index = 1  # Duckburg
        assert screen.handle_key(search_screen.KEY_ENTER) is True
        assert (screen._selected_tag, screen._current_tag) == ("Duckburg", Tags.DUCKBURG)
        assert screen._focus.area == "results"

    def test_enter_past_the_last_chip_does_nothing(self, screen: SearchScreen) -> None:
        screen._focus.chip_index = 9
        screen._handle_tags_enter(cast("list[Button]", screen._get_tag_chip_buttons()))
        assert (screen._selected_tag, screen._focus.area) == ("", "tags")

    def test_down_walks_the_list_and_stops_at_its_end(
        self, screen: SearchScreen, loguru_sink: list[str]
    ) -> None:
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert loguru_sink[-1] == 'Nav focus on _TagChipButton "Duckburg".'
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.chip_index == 1

    def test_up_walks_back_and_off_the_top_is_the_box(self, screen: SearchScreen) -> None:
        screen._focus.chip_index = 1
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert screen._focus.chip_index == 0
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen.ids.tag_search_input.focus) == ("input", True)

    def test_up_off_the_top_is_the_picked_tags_when_there_are_some(
        self, screen: SearchScreen
    ) -> None:
        with patch.object(screen, "_run_tag_basket"):
            screen._toggle_tag_basket("Duckburg")
        assert screen.handle_key(search_screen.KEY_UP) is True
        assert (screen._focus.area, screen._tag_basket_row.focused) == ("basket", 0)

    def test_tab_is_the_stories_and_right_the_era(self, screen: SearchScreen) -> None:
        assert screen.handle_key(search_screen.KEY_TAB) is True
        assert screen._focus.area == "results"
        screen._focus.area = FocusArea.TAGS
        assert screen.handle_key(search_screen.KEY_RIGHT) is True  # onto the +
        assert screen.handle_key(search_screen.KEY_RIGHT) is True  # then the era row
        assert (screen._focus.area, screen._era_rows["Tag"].focused) == ("era", 0)

    def test_down_from_the_box_is_the_list_or_else_the_stories(self, screen: SearchScreen) -> None:
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert (screen._focus.area, screen._focus.chip_index) == ("tags", 0)

        screen.ids.tag_chips_layout.clear_widgets()
        screen._focus.area = FocusArea.INPUT
        assert screen.handle_key(search_screen.KEY_DOWN) is True
        assert screen._focus.area == "results"


def test_listed_stories_carry_their_detail_and_keep_their_title() -> None:
    screen = _make_bare_screen()
    layout = BoxLayout()
    screen._populate_title_results(
        layout, ["The Golden Helmet"], MagicMock(), mode=SearchScreenMode.TITLE
    )
    [row] = layout.children
    assert row.text == "The Golden Helmet"
    assert row.detail == "FC 408, 1952"


def test_a_cover_row_says_cover_and_opens_the_cover() -> None:
    screen = _make_bare_screen()
    screen._mark_result_selected = MagicMock()
    layout = BoxLayout()
    on_select = MagicMock()
    screen._populate_title_results(
        layout, ["(Four Color #223 Cover)"], on_select, mode=SearchScreenMode.TITLE
    )
    [row] = layout.children
    assert row.text == "[Cover]"
    assert row.is_cover
    assert row.detail == "FC 223, 1949"
    row.dispatch("on_release")
    on_select.assert_called_once_with("(Four Color #223 Cover)")


def test_a_story_row_is_no_cover() -> None:
    screen = _make_bare_screen()
    layout = BoxLayout()
    screen._populate_title_results(
        layout, ["Lost in the Andes!"], MagicMock(), mode=SearchScreenMode.TITLE
    )
    [row] = layout.children
    assert row.text == "Lost in the Andes!"
    assert not row.is_cover


def test_one_letter_in_the_title_box_lists_nothing() -> None:
    """A single letter would list too many titles to be any use: the list is cleared."""
    with patch.object(SearchScreen, "ids", MagicMock()):
        screen = _make_bare_screen()
        screen._search = MagicMock()
        screen.on_title_search_text("g")
        screen.ids.title_results_layout.clear_widgets.assert_called_once_with()
    screen._search.search.assert_not_called()


def _scrolled_down_list() -> tuple[ScrollView, BoxLayout]:
    rows = BoxLayout(orientation="vertical", size_hint_y=None)
    scroll = ScrollView()
    scroll.add_widget(rows)
    scroll.scroll_y = 0  # scrolled to the bottom of an earlier list
    return scroll, rows


def test_a_new_title_list_starts_at_its_first_row() -> None:
    """Pick "US" after scrolling down "CS": the US list starts at its top."""
    screen = _make_bare_screen()
    scroll, rows = _scrolled_down_list()
    screen._populate_title_results(
        rows, ["Lost in the Andes!"], MagicMock(), mode=SearchScreenMode.TITLE
    )
    assert scroll.scroll_y == 1


def test_a_new_word_result_list_starts_at_its_first_row() -> None:
    screen = _make_bare_screen()
    screen._word_search_results = []
    scroll, rows = _scrolled_down_list()
    screen._populate_word_results_layout(rows)
    assert scroll.scroll_y == 1


class TestHiddenScreenTouches:
    """Hidden, the screen's chip rows lie over the showing screen: it takes no presses."""

    @pytest.mark.parametrize(("visible", "handled"), [(False, False), (True, True)])
    def test_only_a_visible_screen_takes_a_touch(self, visible: bool, handled: bool) -> None:
        screen = _make_bare_screen()
        screen.is_visible = visible
        with patch.object(search_screen.FloatLayout, "on_touch_down", return_value=True) as down:
            assert screen.on_touch_down(MagicMock()) is handled
        assert down.called is visible


class TestTagRowPages:
    """A tag's story row lists the tag's pages in it, as the Main Index rows do."""

    def test_the_listed_tags_pages_are_joined_and_sorted(self) -> None:
        """The pages of every listed tag, merged; the tags resolved once for the list."""
        screen = SearchScreen.__new__(SearchScreen)
        andes = ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]
        with (
            patch.object(
                SearchScreen, "_listed_tags", return_value=[Tags.AWFULTONIANS, Tags.SPLASH]
            ) as listed_tags,
            patch.object(
                reader_utils,
                "BARKS_TAGGED_PAGES",
                {
                    (Tags.AWFULTONIANS, Titles.LOST_IN_THE_ANDES): ["19", "20", "26"],
                    (Tags.SPLASH, Titles.LOST_IN_THE_ANDES): ["17", "26"],
                },
            ),
        ):
            pages_of = screen._listed_tags_pages_of()
            assert pages_of(andes) == "17,19-20,26"
            assert pages_of("No Such Story") == ""
        listed_tags.assert_called_once_with()  # once for the list, not per row

    def test_a_role_s_chip_keeps_the_role_s_name(self) -> None:
        screen = SearchScreen.__new__(SearchScreen)
        assert screen._tag_label("foxy pete") == "Foxy Pete"
        assert screen._tag_label("Eiprah Ali") == "Eiprah Ali"

    def test_a_row_notes_a_listed_character_heard_only_in_its_story(self) -> None:
        screen = SearchScreen.__new__(SearchScreen)
        joe = ENUM_TO_STR_TITLE[Titles.SINGAPORE_JOE]
        party = ENUM_TO_STR_TITLE[Titles.DONALDS_PARTY]
        with patch.object(SearchScreen, "_listed_tags", return_value=[Tags.DAISY]) as listed:
            note_of = screen._listed_tags_note_of()
            assert note_of(joe) == "heard only"
            assert note_of(party) == ""
            assert note_of("No Such Story") == ""
        listed.assert_called_once_with()  # once for the list, not per row

    def test_a_row_shows_its_note_last(self) -> None:
        rows = BoxLayout(orientation="vertical")
        screen = SearchScreen.__new__(SearchScreen)
        screen._selected_result_buttons = {}
        joe = ENUM_TO_STR_TITLE[Titles.SINGAPORE_JOE]
        screen._populate_title_results(
            rows,
            [joe],
            lambda _t: None,
            pages_of=lambda _t: "9",
            mode="Title",
            note_of=lambda _t: "heard only",
        )
        (row,) = rows.children
        assert row.detail.endswith(", p 9 (heard only)")

    def test_a_row_shows_the_pages_after_its_issue(self) -> None:
        rows = BoxLayout(orientation="vertical")
        screen = SearchScreen.__new__(SearchScreen)
        screen._selected_result_buttons = {}
        andes = ENUM_TO_STR_TITLE[Titles.LOST_IN_THE_ANDES]
        screen._populate_title_results(
            rows, [andes], lambda _t: None, pages_of=lambda _t: "19-20", mode="Title"
        )
        (row,) = rows.children
        assert row.detail.endswith(", p 19-20")
        screen._populate_title_results(
            rows, [andes], lambda _t: None, pages_of=lambda _t: "", mode="Title"
        )
        (row,) = rows.children
        assert not row.detail.endswith("p ")


@pytest.mark.parametrize(
    ("make_chip", "chip_class"),
    [
        (search_screen._make_era_chip, "_EraChipButton"),
        (search_screen._make_basket_chip, "_BasketChipButton"),
    ],
)
def test_a_row_s_chips_are_of_its_own_class(
    make_chip: Callable[[str, str], Button], chip_class: str
) -> None:
    """Their class is in the focus line the app logs, which the GUI tests match."""
    chip = make_chip("1942-1946", "1942 to 1946")
    assert type(chip).__name__ == chip_class
    assert (chip.value, chip.text) == ("1942-1946", "1942 to 1946")
