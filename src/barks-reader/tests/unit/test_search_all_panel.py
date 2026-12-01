# ruff: noqa: SLF001
"""The All search's list: its headings and rows, what it logs, and what a press does."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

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
    WikiNoteRow,
    WikiRow,
    WikiState,
    WordQueryRow,
    WordRow,
)
from barks_reader.core.search_focus import SearchScreenMode
from barks_reader.ui import search_all_panel
from barks_reader.ui.search_all_panel import (
    AllSearchPanel,
    heading_text,
    row_detail,
    row_text,
    wiki_count,
)
from barks_reader.ui.search_widgets import COVER_ROW_TEXT, _AllSectionHeading, _SearchResultButton
from kivy.uix.boxlayout import BoxLayout
from okf_reader.core.search import BREADCRUMB_SEP, SearchHit

if TYPE_CHECKING:
    from barks_reader.ui.search_all_panel import OtherRow

HELMET = TitleRow(Titles.GOLDEN_HELMET_THE, "The Golden Helmet")
FLEECING = TitleRow(Titles.GOLDEN_FLEECING_THE, "The Golden Fleecing")
COVER = TitleRow(Titles.COMICS_AND_STORIES_104_COVER, "(Comics and Stories #104 Cover)")
GYRO_TAG = TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 47))
ONE_STORY_TAG = TagRow(TagMatch(Tags.GYRO_GEARLOOSE, "Gyro Gearloose", 1))
GYRO_PAGE = Path("/wiki/concept/characters/gyro-gearloose.md")
GYRO_HIT = SearchHit(GYRO_PAGE, "Gyro Gearloose", f"Concept{BREADCRUMB_SEP}Characters", "title", 9)
GYRO_WIKI = WikiRow(GYRO_HIT, "Gyro Gearloose")

GYRO = AllSearchResult(
    "gyro",
    (
        Section(SectionKind.TITLES, (HELMET,), 1),
        Section(
            SectionKind.WIKI,
            (GYRO_WIKI, GYRO_WIKI, MoreRow(SectionKind.WIKI, "gyro")),
            50,
            at_least=True,
        ),
    ),
    WikiState.READY,
)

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
    search.wiki_index_build.return_value = None  # no index waiting to be built
    return search


@pytest.fixture
def callbacks() -> dict[str, MagicMock]:
    return {
        "on_title": MagicMock(),
        "on_wiki": MagicMock(),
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
            log_markers.ALL_SEARCH_RESULTS.format(
                text="gold", titles=15, tags=1, words=2, wiki="no"
            ),
            log_markers.ALL_SEARCH_RESULTS.format(text="g", titles=0, tags=0, words=0, wiki="no"),
        ]
        assert (
            loguru_sink[0]
            == "Search results: all for 'gold': 15 titles, 1 tags, 2 words, no wiki pages."
        )

    @pytest.mark.parametrize(
        ("result", "wiki"),
        [
            (AllSearchResult("gyro"), "no"),
            (AllSearchResult("gyro", wiki_state=WikiState.BUILDING), "building"),
            (AllSearchResult("gyro", wiki_state=WikiState.FAILED), "failed"),
            (GYRO, "50"),
            (AllSearchResult("xq", wiki_state=WikiState.READY), "0"),
        ],
    )
    def test_the_wiki_is_counted_once_its_index_is_built(
        self, result: AllSearchResult, wiki: str
    ) -> None:
        assert wiki_count(result) == wiki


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


class TestTheWiki:
    @pytest.fixture
    def wiki_panel(self, panel: AllSearchPanel, search: MagicMock) -> AllSearchPanel:
        search.search.return_value = GYRO
        return panel

    def test_a_wiki_row_marks_itself_then_opens_its_page(
        self, wiki_panel: AllSearchPanel, callbacks: dict[str, MagicMock], loguru_sink: list[str]
    ) -> None:
        order = MagicMock()
        order.attach_mock(callbacks["on_row_released"], "released")
        order.attach_mock(callbacks["on_wiki"], "wiki")
        wiki_panel.show("gyro")
        row = wiki_panel.rows()[1]
        row.dispatch("on_release")
        assert order.mock_calls == [("released", (row,), {}), ("wiki", (GYRO_PAGE, None), {})]
        assert log_markers.ALL_SEARCH_WIKI_OPENED.format(title="Gyro Gearloose") in loguru_sink
        callbacks["on_hand_off"].assert_not_called()

    def test_more_wiki_pages_opens_the_wiki_searching_the_text(
        self, wiki_panel: AllSearchPanel, callbacks: dict[str, MagicMock], loguru_sink: list[str]
    ) -> None:
        wiki_panel.show("gyro")
        wiki_panel.rows()[-1].dispatch("on_release")
        callbacks["on_wiki"].assert_called_once_with(None, "gyro")
        assert log_markers.ALL_SEARCH_WIKI_SEARCHED.format(text="gyro") in loguru_sink
        callbacks["on_hand_off"].assert_not_called()

    @pytest.mark.parametrize("state", [WikiState.BUILDING, WikiState.FAILED])
    def test_a_note_is_listed_but_the_keys_pass_it(
        self, panel: AllSearchPanel, search: MagicMock, layout: BoxLayout, state: WikiState
    ) -> None:
        search.search.return_value = AllSearchResult(
            "gyro",
            (
                Section(SectionKind.TITLES, (HELMET,), 1),
                Section(SectionKind.WIKI, (WikiNoteRow(state),), 0),
            ),
            state,
        )
        with patch.object(panel, "warm_wiki"):
            panel.show("gyro")
        assert [line for _, line in _lines(layout)][-2:] == [
            "Wiki",
            search_all_panel.WIKI_NOTES[state],
        ]
        assert [row.text for row in panel.rows()] == ["The Golden Helmet"]

    def test_the_index_is_built_on_a_thread_once_whatever_asks(
        self, panel: AllSearchPanel, search: MagicMock, loguru_sink: list[str]
    ) -> None:
        build = MagicMock()
        search.wiki_index_build.return_value = build
        search.search.return_value = AllSearchResult("gyro", wiki_state=WikiState.BUILDING)
        with patch.object(search_all_panel.threading, "Thread") as thread:
            panel.warm_wiki()
            panel.show("gyro")
            panel.warm_wiki()
        thread.assert_called_once_with(target=panel._build_wiki_index, args=(build,), daemon=True)
        thread.return_value.start.assert_called_once_with()
        assert loguru_sink.count(log_markers.ALL_SEARCH_WIKI_INDEX.format(state="building")) == 1

    def test_no_build_is_begun_for_an_index_not_waiting_for_one(
        self, panel: AllSearchPanel, search: MagicMock
    ) -> None:
        search.wiki_index_build.return_value = None  # built, failed, or no wiki
        with patch.object(search_all_panel.threading, "Thread") as thread:
            panel.warm_wiki()
        thread.assert_not_called()

    def test_the_build_s_end_is_brought_to_the_ui_thread(self, panel: AllSearchPanel) -> None:
        with (
            patch.object(search_all_panel.Clock, "schedule_once") as schedule,
            patch.object(panel, "_wiki_index_done") as done,
        ):
            panel._build_wiki_index(MagicMock(return_value=WikiState.READY))
            done.assert_not_called()
            schedule.call_args.args[0](0)
        done.assert_called_once_with(WikiState.READY)

    def test_once_built_only_the_wiki_s_section_is_listed_again(
        self,
        panel: AllSearchPanel,
        search: MagicMock,
        layout: BoxLayout,
        callbacks: dict[str, MagicMock],
        loguru_sink: list[str],
    ) -> None:
        """The rows above stay, the one last pressed too: Go Back to All still finds it."""
        building = AllSearchResult(
            "gyro",
            (
                Section(SectionKind.TITLES, (HELMET, FLEECING), 2),
                Section(SectionKind.WIKI, (WikiNoteRow(WikiState.BUILDING),), 0),
            ),
            WikiState.BUILDING,
        )
        search.search.return_value = building
        with patch.object(panel, "warm_wiki"):
            panel.show("gyro")
        pressed = panel.rows()[1]
        pressed.dispatch("on_release")
        callbacks["on_listed"].reset_mock()

        search.search.return_value = AllSearchResult(
            "gyro", (*building.sections[:1], GYRO.sections[1]), WikiState.READY
        )
        panel._wiki_index_done(WikiState.READY)

        assert panel.last_pressed is pressed
        assert panel.rows()[1] is pressed
        assert [line for _, line in _lines(layout)] == [
            "Titles (2)",
            "The Golden Helmet",
            "The Golden Fleecing",
            "Wiki (50+)",
            "Gyro Gearloose",
            "Gyro Gearloose",
            'More wiki pages: search the wiki for "gyro"',
        ]
        callbacks["on_listed"].assert_not_called()
        # The list first: a GUI test waits for the index's end, then counts the lists.
        assert loguru_sink[-2:] == [
            log_markers.ALL_SEARCH_RESULTS.format(text="gyro", titles=2, tags=0, words=0, wiki=50),
            log_markers.ALL_SEARCH_WIKI_INDEX.format(state="ready"),
        ]

    def test_once_built_with_nothing_typed_nothing_is_listed(
        self, panel: AllSearchPanel, search: MagicMock, loguru_sink: list[str]
    ) -> None:
        panel._wiki_index_done(WikiState.FAILED)
        search.search.assert_not_called()
        assert loguru_sink == [log_markers.ALL_SEARCH_WIKI_INDEX.format(state="failed")]

    @pytest.mark.parametrize("text", ["gyro", ""], ids=["text typed", "nothing typed"])
    def test_a_bundle_set_during_the_build_has_its_index_built_as_that_one_ends(
        self, panel: AllSearchPanel, search: MagicMock, layout: BoxLayout, text: str
    ) -> None:
        """Left to the next keystroke, the section said "searching" with nothing building."""
        old_build, new_build = MagicMock(), MagicMock()
        search.wiki_index_build.return_value = old_build
        search.search.return_value = AllSearchResult(
            text,
            (Section(SectionKind.WIKI, (WikiNoteRow(WikiState.BUILDING),), 0),) if text else (),
        )
        with patch.object(search_all_panel.threading, "Thread") as thread:
            panel.show(text)
            panel.warm_wiki()
            thread.assert_called_once_with(
                target=panel._build_wiki_index, args=(old_build,), daemon=True
            )
            search.wiki_index_build.return_value = new_build  # the new bundle's searcher
            panel._wiki_index_done(WikiState.READY)
        assert thread.call_args_list[1:] == [
            ((), {"target": panel._build_wiki_index, "args": (new_build,), "daemon": True})
        ]
        if text:
            assert [line for _, line in _lines(layout)][-1] == search_all_panel.WIKI_NOTES[
                WikiState.BUILDING
            ]

    def test_an_index_built_with_no_other_waiting_starts_no_build(
        self, panel: AllSearchPanel, search: MagicMock
    ) -> None:
        search.wiki_index_build.return_value = MagicMock()
        with patch.object(search_all_panel.threading, "Thread") as thread:
            panel.warm_wiki()
            search.wiki_index_build.return_value = None  # built: no build is wanted
            panel._wiki_index_done(WikiState.READY)
            panel.warm_wiki()
        thread.assert_called_once()


class TestTexts:
    @pytest.mark.parametrize(
        ("section", "heading"),
        [
            (Section(SectionKind.TITLES, (HELMET,), 1), "Titles (1)"),
            (Section(SectionKind.TAGS, (GYRO_TAG,), 6), "Tags (6)"),
            (Section(SectionKind.WORDS, (WordQueryRow("zzzz"),), 0), "Words"),
            (Section(SectionKind.WIKI, (GYRO_WIKI,), 3), "Wiki (3)"),
            (Section(SectionKind.WIKI, (GYRO_WIKI,), 50, at_least=True), "Wiki (50+)"),
            (Section(SectionKind.WIKI, (WikiNoteRow(WikiState.BUILDING),), 0), "Wiki"),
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
            (
                MoreRow(SectionKind.WIKI, "gyro"),
                'More wiki pages: search the wiki for "gyro"',
                "",
            ),
            (GYRO_WIKI, "Gyro Gearloose", "Characters"),
            (WikiNoteRow(WikiState.BUILDING), "Wiki: searching\u2026", ""),
            (WikiNoteRow(WikiState.FAILED), "Wiki search unavailable", ""),
        ],
    )
    def test_what_a_row_says(self, row: OtherRow, text: str, detail: str) -> None:
        assert row_text(row) == text
        assert row_detail(row) == detail

    def test_a_story_row_is_made_as_the_title_search_makes_its_rows(
        self, panel: AllSearchPanel, search: MagicMock
    ) -> None:
        """One maker for both: a change to a story's row there shows here too."""
        search.search.return_value = AllSearchResult(
            "helmet", (Section(SectionKind.TITLES, (HELMET, FLEECING), 2),)
        )
        made = [_SearchResultButton(text="a story's row"), _SearchResultButton(text="another")]
        with patch.object(search_all_panel, "story_row", side_effect=made) as story_row:
            panel.show("helmet")
        assert [call.args for call in story_row.call_args_list] == [
            (HELMET.display, 0),
            (FLEECING.display, 1),
        ]
        assert panel.rows() == made

    def test_a_story_row_says_its_issue_and_year(
        self, panel: AllSearchPanel, search: MagicMock
    ) -> None:
        search.search.return_value = AllSearchResult(
            "helmet", (Section(SectionKind.TITLES, (HELMET,), 1),)
        )
        panel.show("helmet")
        (row,) = panel.rows()
        assert (row.text, row.detail) == ("The Golden Helmet", "FC 408, 1952")

    def test_a_cover_row_says_it_is_one(self, panel: AllSearchPanel, search: MagicMock) -> None:
        search.search.return_value = AllSearchResult(
            "cs 104", (Section(SectionKind.TITLES, (COVER,), 1),)
        )
        panel.show("cs 104")
        (row,) = panel.rows()
        assert row.text == COVER_ROW_TEXT
        assert row.is_cover
