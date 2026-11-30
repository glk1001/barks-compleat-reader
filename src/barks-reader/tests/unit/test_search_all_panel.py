"""The All search's list: its headings and rows, what it logs, and what a press does."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from barks_fantagraphics.barks_tags import Tags
from barks_fantagraphics.barks_titles import Titles
from barks_fantagraphics.tag_query import TagMatch
from barks_reader.core import log_markers
from barks_reader.core.all_search import (
    AllSearch,
    AllSearchResult,
    HandOff,
    MoreRow,
    Section,
    SectionKind,
    TagRow,
    TitleRow,
    WordQueryRow,
    WordRow,
)
from barks_reader.core.search_focus import SearchScreenMode
from barks_reader.ui.search_all_panel import AllSearchPanel, heading_text, row_detail, row_text
from barks_reader.ui.search_widgets import COVER_ROW_TEXT, _AllSectionHeading, _SearchResultButton
from kivy.uix.boxlayout import BoxLayout

if TYPE_CHECKING:
    from barks_reader.core.all_search import AllSearchRow

HELMET = TitleRow(Titles.GOLDEN_HELMET_THE, "The Golden Helmet")
FLEECING = TitleRow(Titles.GOLDEN_FLEECING_THE, "The Golden Fleecing")
COVER = TitleRow(Titles.COMICS_AND_STORIES_104_COVER, "(Comics and Stories #104 Cover)")
GYRO_TAG = TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 47))
ONE_STORY_TAG = TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 1))

GOLD = AllSearchResult(
    "gold",
    (
        Section(SectionKind.TITLES, (HELMET, FLEECING, MoreRow(SectionKind.TITLES, "gold")), 15),
        Section(SectionKind.TAGS, (GYRO_TAG,), 1),
        Section(SectionKind.WORDS, (WordRow("gold"), WordRow("golden")), 2),
    ),
)


@pytest.fixture
def search() -> MagicMock:
    search = MagicMock(spec=AllSearch)
    search.search.return_value = GOLD
    return search


@pytest.fixture
def callbacks() -> dict[str, MagicMock]:
    return {
        "on_title": MagicMock(),
        "on_hand_off": MagicMock(),
        "on_row_released": MagicMock(),
        "on_listed": MagicMock(),
    }


@pytest.fixture
def layout() -> BoxLayout:
    return BoxLayout(orientation="vertical")


@pytest.fixture
def panel(layout: BoxLayout, search: MagicMock, callbacks: dict[str, MagicMock]) -> AllSearchPanel:
    return AllSearchPanel(layout, search, **callbacks)


def _lines(layout: BoxLayout) -> list[tuple[str, str]]:
    """Return the list top to bottom, each line as ("heading" or "row", its text)."""
    return [
        ("heading" if isinstance(child, _AllSectionHeading) else "row", child.text)
        for child in reversed(layout.children)
    ]


class TestTheList:
    def test_each_section_is_its_heading_over_its_rows(
        self, panel: AllSearchPanel, layout: BoxLayout
    ) -> None:
        panel.show("gold")
        assert _lines(layout) == [
            ("heading", "Titles (15)"),
            ("row", "The Golden Helmet"),
            ("row", "The Golden Fleecing"),
            ("row", 'More titles: search Titles for "gold"'),
            ("heading", "Tags (1)"),
            ("row", "Gyro Gearloose"),
            ("heading", "Words (2)"),
            ("row", "gold"),
            ("row", "golden"),
        ]

    def test_the_keys_stop_on_the_rows_and_not_the_headings(
        self, panel: AllSearchPanel, layout: BoxLayout
    ) -> None:
        panel.show("gold")
        rows = panel.rows()
        assert [row.text for row in rows][:3] == [
            "The Golden Helmet",
            "The Golden Fleecing",
            'More titles: search Titles for "gold"',
        ]
        assert len(rows) == len(layout.children) - len(GOLD.sections)
        assert all(isinstance(row, _SearchResultButton) for row in rows)

    def test_each_section_s_stripes_start_again(self, panel: AllSearchPanel) -> None:
        panel.show("gold")
        assert [row.row_index for row in panel.rows()] == [0, 1, 2, 0, 0, 1]

    def test_a_new_text_replaces_the_list(
        self, panel: AllSearchPanel, layout: BoxLayout, search: MagicMock
    ) -> None:
        panel.show("gold")
        search.search.return_value = AllSearchResult("go")
        panel.show("go")
        assert layout.children == []
        assert panel.rows() == []

    def test_the_stories_listed_are_handed_on_for_the_background(
        self, panel: AllSearchPanel, callbacks: dict[str, MagicMock], search: MagicMock
    ) -> None:
        panel.show("gold")
        callbacks["on_listed"].assert_called_once_with(
            [Titles.GOLDEN_HELMET_THE, Titles.GOLDEN_FLEECING_THE]
        )
        search.search.return_value = AllSearchResult("g")
        panel.show("g")
        callbacks["on_listed"].assert_called_with([])


class TestTheLog:
    def test_every_keystroke_logs_what_each_search_found(
        self, panel: AllSearchPanel, search: MagicMock, loguru_sink: list[str]
    ) -> None:
        panel.show("gold")
        search.search.return_value = AllSearchResult("g")
        panel.show("g")
        assert loguru_sink == [
            log_markers.ALL_SEARCH_RESULTS.format(text="gold", titles=15, tags=1, words=2),
            log_markers.ALL_SEARCH_RESULTS.format(text="g", titles=0, tags=0, words=0),
        ]
        assert loguru_sink[0] == "Search results: all for 'gold': 15 titles, 1 tags, 2 words."


class TestPresses:
    def test_a_story_row_marks_itself_then_opens_its_story(
        self, panel: AllSearchPanel, callbacks: dict[str, MagicMock]
    ) -> None:
        order = MagicMock()
        order.attach_mock(callbacks["on_row_released"], "released")
        order.attach_mock(callbacks["on_title"], "title")
        panel.show("gold")
        row = panel.rows()[1]
        row.dispatch("on_release")
        assert order.mock_calls == [
            ("released", (row,), {}),
            ("title", ("The Golden Fleecing",), {}),
        ]

    @pytest.mark.parametrize(
        ("index", "hand_off"),
        [
            (2, HandOff(SearchScreenMode.TITLE, "gold")),
            (3, HandOff(SearchScreenMode.TAG, "Gyro Gearloose", pick=True)),
            (4, HandOff(SearchScreenMode.WORD, "gold", pick=True)),
        ],
        ids=["more titles", "tag", "word"],
    )
    def test_the_other_rows_mark_themselves_then_hand_the_user_on(
        self,
        panel: AllSearchPanel,
        callbacks: dict[str, MagicMock],
        index: int,
        hand_off: HandOff,
    ) -> None:
        order = MagicMock()
        order.attach_mock(callbacks["on_row_released"], "released")
        order.attach_mock(callbacks["on_hand_off"], "hand_off")
        panel.show("gold")
        row = panel.rows()[index]
        row.dispatch("on_release")
        assert order.mock_calls == [("released", (row,), {}), ("hand_off", (hand_off,), {})]
        callbacks["on_title"].assert_not_called()

    def test_the_row_last_pressed_is_kept_until_the_list_is_rebuilt(
        self, panel: AllSearchPanel
    ) -> None:
        panel.show("gold")
        assert panel.last_pressed is None
        row = panel.rows()[3]
        row.dispatch("on_release")
        assert panel.last_pressed is row
        panel.show("gold")
        assert panel.last_pressed is None


class TestTexts:
    @pytest.mark.parametrize(
        ("section", "heading"),
        [
            (Section(SectionKind.TITLES, (HELMET,), 1), "Titles (1)"),
            (Section(SectionKind.TAGS, (GYRO_TAG,), 6), "Tags (6)"),
            (Section(SectionKind.WORDS, (WordQueryRow("zzzz"),), 0), "Words"),
        ],
    )
    def test_a_heading_counts_what_its_search_found(self, section: Section, heading: str) -> None:
        assert heading_text(section) == heading

    @pytest.mark.parametrize(
        ("row", "text", "detail"),
        [
            (GYRO_TAG, "Gyro Gearloose", "47 stories"),
            (ONE_STORY_TAG, "Gyro Gearloose", "1 story"),
            (WordRow("gyro"), "gyro", ""),
            (WordQueryRow("gold NEAR mine"), 'Search Words for "gold NEAR mine"', ""),
            (MoreRow(SectionKind.TAGS, "gyro"), 'More tags: search Tags for "gyro"', ""),
            (MoreRow(SectionKind.WORDS, "gyro"), 'More words: search Words for "gyro"', ""),
        ],
    )
    def test_what_a_row_says(self, row: AllSearchRow, text: str, detail: str) -> None:
        assert row_text(row) == text
        assert row_detail(row) == detail

    def test_a_story_row_says_its_issue_and_year(self) -> None:
        assert row_text(HELMET) == "The Golden Helmet"
        assert row_detail(HELMET)  # as the title search's row: "FC 408, 1952"

    def test_a_cover_row_says_it_is_one(self, panel: AllSearchPanel, search: MagicMock) -> None:
        search.search.return_value = AllSearchResult(
            "cs 104", (Section(SectionKind.TITLES, (COVER,), 1),)
        )
        panel.show("cs 104")
        (row,) = panel.rows()
        assert row.text == COVER_ROW_TEXT
        assert row.is_cover
