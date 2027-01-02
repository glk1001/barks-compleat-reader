# ruff: noqa: PLR2004

from __future__ import annotations

import dataclasses
import json
from datetime import date
from enum import Enum
from functools import partial
from typing import TYPE_CHECKING
from unittest.mock import MagicMock, patch

import barks_reader.core.navigation.tree_spec
import pytest
from barks_fantagraphics import barks_tags
from barks_fantagraphics.barks_tags import (
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_CATEGORIES_TITLES,
    BARKS_TAG_GROUPS,
    ONE_OFF_CHARACTER_LETTERS,
    TagCategories,
    TagGroups,
    Tags,
    get_sorted_tagged_titles,
    get_tag_titles,
)
from barks_fantagraphics.barks_titles import (
    US_1_FC_ISSUE_NUM,
    US_2_FC_ISSUE_NUM,
    US_3_FC_ISSUE_NUM,
    Titles,
)
from barks_fantagraphics.comic_issues import Issues
from barks_fantagraphics.fanta_comics_info import (
    SERIES_COVERS,
    SERIES_CS,
    SERIES_DDA,
    SERIES_ONE_PAGERS,
    SERIES_USA,
    get_fanta_info,
    get_num_comic_book_titles,
)
from barks_reader.core.document_chapters import DocumentChapter
from barks_reader.core.filtered_title_lists import FilteredTitleLists
from barks_reader.core.hyphen_break_engine import SOFT_HYPHEN
from barks_reader.core.navigation import (
    ArticleDestination,
    AtlasDestination,
    CategoryDestination,
    CharactersDestination,
    ChooseForMeDestination,
    ContinueReadingDestination,
    Destination,
    DocumentDestination,
    ExplorationsDestination,
    HistoryDestination,
    IllustratedHistoryDestination,
    IrregularPanelsDestination,
    LedgerDestination,
    NodeKind,
    NodeSpec,
    OnlyUnreadDestination,
    PlaylistDestination,
    PlaylistsDestination,
    PressAction,
    QuotesDestination,
    RandomTitlesDestination,
    ReadingDestination,
    SignsDestination,
    SilhouettesDestination,
    SoundEffectsDestination,
    SplashesDestination,
    TagDestination,
    TagGroupDestination,
    TagYearRangeDestination,
    ThisMonthDestination,
    TitleDestination,
    WhyUncensoredDocDestination,
    YearRangeKind,
    build_reader_tree_spec,
)
from barks_reader.core.navigation.tree_spec import (
    _CHARACTER_RANDOM_NODES,
    MIN_CHARACTER_TITLES,
    NUM_RANDOM_TITLES,
    TAG_YEAR_RANGES,
    _fanta_infos,
    _get_count_extra_text,
    _get_cs_year_range_extra_text,
    _get_us_year_range_extra_text,
    _tag_year_range_specs,
)
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.playlists import PLAYLISTS
from barks_reader.core.read_state import ReadState, ReadStates
from barks_reader.core.reader_consts_and_types import (
    APPENDIX_NODE_TEXT,
    ARTICLE_TITLE_TEXTS,
    CHOOSE_FOR_ME_NODE_TEXT,
    CHRONO_YEAR_RANGES,
    CONTINUE_READING_NODE_TEXT,
    COVER_YEAR_RANGES,
    CS_YEAR_RANGES,
    FROM_FAVOURITES_NODE_TEXT,
    FROM_THE_1940S_NODE_TEXT,
    FROM_THE_1950S_NODE_TEXT,
    FROM_THE_1960S_NODE_TEXT,
    HISTORY_NODE_TEXT,
    INDEX_NODE_TEXT,
    INTRO_ILLUSTRATED_HISTORY_TEXT,
    INTRO_NODE_TEXT,
    NOTHING_TO_CONTINUE_TEXT,
    NOTHING_UNREAD_TEXT,
    ONE_PAGER_YEAR_RANGES,
    ONLY_NOT_YET_READ_NODE_TEXT,
    PLAYLISTS_NODE_TEXT,
    RANDOM_TITLE_YEAR_RANGES,
    READING_NODE_TEXT,
    SEARCH_NODE_TEXT,
    SURPRISE_ME_NODE_TEXT,
    THE_STORIES_NODE_TEXT,
    US_YEAR_RANGES,
    WITH_BEAGLE_BOYS_NODE_TEXT,
    WITH_DAISY_NODE_TEXT,
    WITH_GLADSTONE_NODE_TEXT,
    WITH_GRANDMA_DUCK_NODE_TEXT,
    WITH_GYRO_NODE_TEXT,
    WITH_SCROOGE_NODE_TEXT,
)
from barks_reader.core.reader_formatter import get_markup_text_with_num_titles
from barks_reader.core.this_month import (
    MonthDate,
    get_month_group_heading,
    get_month_node_text,
    get_stories_in_month,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator
    from pathlib import Path

    from barks_fantagraphics.fanta_comics_info import FantaComicBookInfo


@pytest.fixture(scope="module")
def title_lists() -> dict[str, list[FantaComicBookInfo]]:
    return FilteredTitleLists(include_one_pagers_in_chrono=False).get_title_lists()


@pytest.fixture
def reader_settings(tmp_path: Path) -> MagicMock:
    settings = MagicMock()
    settings.wiki_bundle_dir = None
    settings.choose_only_unread = False
    _without_history(settings, tmp_path)
    wall_file = tmp_path / "wall.zip"
    wall_file.write_bytes(b"")
    settings.sys_file_paths.get_sound_effects_file.return_value = wall_file
    settings.sys_file_paths.get_characters_file.return_value = wall_file
    settings.sys_file_paths.get_signs_file.return_value = wall_file
    settings.sys_file_paths.get_splashes_file.return_value = wall_file
    settings.sys_file_paths.get_silhouettes_file.return_value = wall_file
    settings.sys_file_paths.get_irregular_panels_file.return_value = wall_file
    return settings


def _without_history(settings: MagicMock, tmp_path: Path) -> None:
    """Give `settings` no illustrated-history chapters, so the tree has no history node."""
    settings.sys_file_paths.get_illustrated_history_doc_dir.return_value = tmp_path / "none"


# The day every tree here is built on, unless a test names another: a November day on
# which Barks submitted no story.
_TODAY = date(2026, 11, 19)


def _build_specs(
    settings: MagicMock,
    title_lists: dict[str, list[FantaComicBookInfo]],
    read_states: Callable[[], ReadStates] | None = None,
    today: date = _TODAY,
) -> tuple[NodeSpec, ...]:
    """Build the tree from `settings` with no favourites.

    Favourites are read from a user file and mutate global tag data; this keeps the
    spec build hermetic.
    """
    with (
        patch.object(barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]),
        patch.object(
            barks_reader.core.navigation.tree_spec,
            "special_case_personal_favourites_tag_update",
        ),
    ):
        return build_reader_tree_spec(
            settings,
            title_lists,
            include_one_pagers_in_chrono=False,
            read_states=read_states,
            today=today,
        )


@pytest.fixture
def specs(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> tuple[NodeSpec, ...]:
    return _build_specs(reader_settings, title_lists)


# --- Structural snapshots -------------------------------------------------------
#
# The hand-written subtrees (everything except the generated year-range/series/tag
# rows) are compared field-by-field against a rendered snapshot rather than by
# spot-checking one attribute at a time. Every `NodeSpec` field is a hand-typed
# literal, so a wrong destination, a wrong press action, or a swapped
# registration hook is invisible to a partial assertion but changes what the tree
# actually navigates to.


def _render_value(value: object) -> str:
    # Enums render by name: their `auto()` values shift whenever a member is
    # inserted, and a snapshot must not churn on that.
    if isinstance(value, Enum):
        return f"{type(value).__name__}.{value.name}"
    return repr(value)


def _render_destination(destination: object) -> str:
    if destination is None:
        return "None"
    fields = ", ".join(
        f"{field.name}={_render_value(getattr(destination, field.name))}"
        for field in dataclasses.fields(destination)  # ty: ignore[invalid-argument-type]
    )
    return f"{type(destination).__name__}({fields})"


def _summarise(spec: NodeSpec, depth: int = 0, max_depth: int | None = None) -> list[str]:
    """Render `spec` and its children as one indented line per node."""
    lines = [
        "  " * depth
        + " ".join(
            [
                spec.kind.name,
                f"text={spec.text!r}",
                f"dest={_render_destination(spec.destination)}",
                f"press={spec.press_action.name}",
                f"register={spec.register_as.name if spec.register_as else None}",
                f"lazy={spec.lazy_children is not None}",
                f"repopulate={spec.repopulate_on_expand}",
            ]
        )
    ]
    if max_depth is None or depth < max_depth:
        for child in spec.children:
            lines.extend(_summarise(child, depth + 1, max_depth))
    return lines


def _assert_snapshot(spec: NodeSpec, expected: str, max_depth: int | None = None) -> None:
    assert _summarise(spec, max_depth=max_depth) == expected.strip("\n").split("\n")


_INTRO_SNAPSHOT = """
MAIN text='Introduction' dest=IntroDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  MAIN text='The Compleat Barks Disney Reader' dest=IntroDocDestination() press=OPEN_INTRO_DOC register=None lazy=False repopulate=False
  MAIN text='How to Use the Barks Reader' dest=HowToDocDestination() press=OPEN_HOW_TO_DOC register=None lazy=False repopulate=False
  MAIN text='Don Ault: Fantagraphics Introduction' dest=ArticleDestination(view_state=ViewStates.ON_INTRO_DON_AULT_FANTA_INTRO_NODE, article_title=Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION) press=OPEN_ARTICLE register=None lazy=False repopulate=False
  MAIN text='By the Numbers' dest=CorpusStatsDestination() press=OPEN_CORPUS_STATS register=None lazy=False repopulate=False
"""  # noqa: E501

# Depth-limited: the four rows under it are hand-written, everything below them is
# generated and covered by `TestStoriesSubtree`.
_STORIES_SNAPSHOT = """
MAIN text='The Stories' dest=StoriesDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Chronological[/b]' dest=ChronologicalDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Series[/b]' dest=AllSeriesDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Categories[/b]' dest=CategoriesDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Explorations[/b]' dest=ExplorationsDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
"""  # noqa: E501

_EXPLORATIONS_SNAPSHOT = """
STORY_GROUP text='[b]Explorations[/b]' dest=ExplorationsDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Atlas[/b]' dest=AtlasDestination() press=OPEN_ATLAS register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Dollars and Cents[/b]' dest=LedgerDestination() press=OPEN_LEDGER register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Quotable Barks[/b]' dest=QuotesDestination() press=OPEN_QUOTES register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Characters[/b]' dest=CharactersDestination() press=OPEN_CHARACTERS register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Sound Effects[/b]' dest=SoundEffectsDestination() press=OPEN_SOUND_EFFECTS register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Signs and Headlines[/b]' dest=SignsDestination() press=OPEN_SIGNS register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Splashes[/b]' dest=SplashesDestination() press=OPEN_SPLASHES register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Silhouettes[/b]' dest=SilhouettesDestination() press=OPEN_SILHOUETTES register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Irregular Panels[/b]' dest=IrregularPanelsDestination() press=OPEN_IRREGULAR_PANELS register=None lazy=False repopulate=False
"""  # noqa: E501

_SEARCH_SNAPSHOT = """
MAIN text='Search' dest=SearchDestination() press=TOGGLE_ONLY register=SEARCH lazy=False repopulate=False
  STORY_GROUP text='All' dest=AllSearchDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
  STORY_GROUP text='Titles' dest=TitleSearchDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
  STORY_GROUP text='Tags' dest=TagSearchDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
  STORY_GROUP text='Words' dest=WordSearchDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
"""  # noqa: E501

_APPENDIX_SNAPSHOT = """
MAIN text='Appendix' dest=AppendixDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  MAIN text='Rich Tommaso: On Coloring Barks' dest=ArticleDestination(view_state=ViewStates.ON_APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_NODE, article_title=Titles.RICH_TOMMASO___ON_COLORING_BARKS) press=OPEN_ARTICLE register=None lazy=False repopulate=False
  MAIN text='Don Ault: Life Among the Ducks' dest=ArticleDestination(view_state=ViewStates.ON_APPENDIX_DON_AULT_LIFE_AMONG_DUCKS_NODE, article_title=Titles.DON_AULT___LIFE_AMONG_THE_DUCKS) press=OPEN_ARTICLE register=None lazy=False repopulate=False
  MAIN text='Maggie Thompson: Comics Readers Find...' dest=ArticleDestination(view_state=ViewStates.ON_APPENDIX_MAGGIE_THOMPSON_COMICS_READERS_FIND_COMIC_BOOK_GOLD_NODE, article_title=Titles.MAGGIE_THOMPSON___COMICS_READERS_FIND_COMIC_BOOK_GOLD) press=OPEN_ARTICLE register=None lazy=False repopulate=False
  MAIN text='George Lucas: An Appreciation' dest=ArticleDestination(view_state=ViewStates.ON_APPENDIX_GEORGE_LUCAS_AN_APPRECIATION_NODE, article_title=Titles.GEORGE_LUCAS___AN_APPRECIATION) press=OPEN_ARTICLE register=None lazy=False repopulate=False
  MAIN text='Censorship Fixes and Other Changes' dest=CensorshipFixesDocDestination() press=OPEN_CENSORSHIP_FIXES_DOC register=None lazy=False repopulate=False
  MAIN text='Statistics' dest=StatisticsDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
"""  # noqa: E501

_INDEX_SNAPSHOT = """
MAIN text='Indexes' dest=IndexDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  MAIN text='Main Index' dest=MainIndexDestination() press=SET_VIEW_STATE register=MAIN_INDEX lazy=False repopulate=False
  MAIN text='Speech Bubble Index' dest=SpeechIndexDestination() press=TOGGLE_ONLY register=SPEECH_INDEX lazy=False repopulate=False
    MAIN text='Words' dest=SpeechWordsDestination() press=SET_VIEW_STATE register=None lazy=False repopulate=False
    MAIN text='Names' dest=NamesIndexDestination() press=SET_VIEW_STATE register=NAMES_INDEX lazy=False repopulate=False
    MAIN text='Locations' dest=LocationsIndexDestination() press=SET_VIEW_STATE register=LOCATIONS_INDEX lazy=False repopulate=False
"""  # noqa: E501

# The generated year-range subtrees. Their labels are assembled from the range string,
# a per-kind "extra text" (issue span for CS/US, plain count for one-pagers/covers/
# chrono) and the markup helpers — none of which a count-only assertion can see.
_CHRONO_SNAPSHOT = """
STORY_GROUP text='[b]Chronological[/b]' dest=ChronologicalDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  YEAR_RANGE text='[b]1942-1946[/b] [i](65)[/i]' dest=YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  YEAR_RANGE text='[b]1947-1950[/b] [i](70)[/i]' dest=YearRangeDestination(start=1947, end=1950, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  YEAR_RANGE text='[b]1951-1954[/b] [i](74)[/i]' dest=YearRangeDestination(start=1951, end=1954, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  YEAR_RANGE text='[b]1955-1957[/b] [i](76)[/i]' dest=YearRangeDestination(start=1955, end=1957, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  YEAR_RANGE text='[b]1958-1961[/b] [i](138)[/i]' dest=YearRangeDestination(start=1958, end=1961, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  YEAR_RANGE text='[b]1962-1971[/b] [i](44)[/i]' dest=YearRangeDestination(start=1962, end=1971, kind=YearRangeKind.CHRONO) press=TOGGLE_ONLY register=None lazy=True repopulate=False
"""  # noqa: E501

_SERIES_SNAPSHOT = """
STORY_GROUP text='[b]Series[/b]' dest=AllSeriesDestination() press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text='[b]Comics and Stories[/b] [i](234)[/i]' dest=SeriesDestination(series_name='Comics and Stories') press=TOGGLE_ONLY register=None lazy=False repopulate=False
    YEAR_RANGE text='[b]1942-1946[/b] [i](WDCS 31-79)[/i]' dest=YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1947-1950[/b] [i](WDCS 80-130)[/i]' dest=YearRangeDestination(start=1947, end=1950, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1951-1954[/b] [i](WDCS 131-179)[/i]' dest=YearRangeDestination(start=1951, end=1954, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1955-1957[/b] [i](WDCS 180-217)[/i]' dest=YearRangeDestination(start=1955, end=1957, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1958-1961[/b] [i](WDCS 218-263)[/i]' dest=YearRangeDestination(start=1958, end=1961, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1962-1966[/b] [i](WDCS 264-272)[/i]' dest=YearRangeDestination(start=1962, end=1966, kind=YearRangeKind.CS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Donald Duck Adventures[/b] [i](39)[/i]' dest=SeriesDestination(series_name='Donald Duck Adventures') press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Uncle Scrooge Adventures[/b] [i](51)[/i]' dest=SeriesDestination(series_name='Uncle Scrooge Adventures') press=TOGGLE_ONLY register=None lazy=False repopulate=False
    YEAR_RANGE text='[b]1951-1954[/b] [i](US 1-10)[/i]' dest=YearRangeDestination(start=1951, end=1954, kind=YearRangeKind.US) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1955-1957[/b] [i](US 11-23)[/i]' dest=YearRangeDestination(start=1955, end=1957, kind=YearRangeKind.US) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1958-1961[/b] [i](US 24-38)[/i]' dest=YearRangeDestination(start=1958, end=1961, kind=YearRangeKind.US) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1962-1966[/b] [i](US 39-48)[/i]' dest=YearRangeDestination(start=1962, end=1966, kind=YearRangeKind.US) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Donald Duck Short Stories[/b] [i](14)[/i]' dest=SeriesDestination(series_name='Donald Duck Short Stories') press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Uncle Scrooge Short Stories[/b] [i](29)[/i]' dest=SeriesDestination(series_name='Uncle Scrooge Short Stories') press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Gyro Gearloose[/b] [i](45)[/i]' dest=SeriesDestination(series_name='Gyro Gearloose') press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Misc[/b] [i](55)[/i]' dest=SeriesDestination(series_name='Misc') press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]One Pagers[/b] [i](147)[/i]' dest=SeriesDestination(series_name='One Pagers') press=TOGGLE_ONLY register=None lazy=False repopulate=False
    YEAR_RANGE text='[b]1946-1952[/b] [i](43)[/i]' dest=YearRangeDestination(start=1946, end=1952, kind=YearRangeKind.ONE_PAGER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1953-1956[/b] [i](49)[/i]' dest=YearRangeDestination(start=1953, end=1956, kind=YearRangeKind.ONE_PAGER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1957-1962[/b] [i](55)[/i]' dest=YearRangeDestination(start=1957, end=1962, kind=YearRangeKind.ONE_PAGER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Covers[/b] [i](192)[/i]' dest=SeriesDestination(series_name='Covers') press=TOGGLE_ONLY register=None lazy=False repopulate=False
    YEAR_RANGE text='[b]1948-1952[/b] [i](56)[/i]' dest=YearRangeDestination(start=1948, end=1952, kind=YearRangeKind.COVER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1953-1955[/b] [i](40)[/i]' dest=YearRangeDestination(start=1953, end=1955, kind=YearRangeKind.COVER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1956-1959[/b] [i](55)[/i]' dest=YearRangeDestination(start=1956, end=1959, kind=YearRangeKind.COVER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
    YEAR_RANGE text='[b]1960-1965[/b] [i](41)[/i]' dest=YearRangeDestination(start=1960, end=1965, kind=YearRangeKind.COVER) press=TOGGLE_ONLY register=None lazy=True repopulate=False
"""  # noqa: E501

_FAVOURITES_CATEGORY_SNAPSHOT = """
STORY_GROUP text='[b]Favourites[/b]' dest=CategoryDestination(category='Favourites') press=TOGGLE_ONLY register=None lazy=False repopulate=False
  STORY_GROUP text="[b]Barks' Picks[/b] [i](14)[/i]" dest=TagDestination(tag=Tags.BARKS_FAVOURITES) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]everygeek.net[/b] [i](7)[/i]' dest=TagDestination(tag=Tags.EVERY_GEEK_FAVOURITES) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]My Picks[/b] [i](0)[/i]' dest=TagDestination(tag=Tags.PERSONAL_FAVOURITES) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Peter Schilling[/b] [i](13)[/i]' dest=TagDestination(tag=Tags.PETER_SCHILLING_FAVOURITES) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]Wiki Notable Stories[/b] [i](21)[/i]' dest=TagDestination(tag=Tags.WIKI_NOTABLE_STORIES) press=TOGGLE_ONLY register=None lazy=True repopulate=False
  STORY_GROUP text='[b]The Classics[/b] [i](16)[/i]' dest=TagDestination(tag=Tags.CLASSICS) press=TOGGLE_ONLY register=None lazy=True repopulate=False
"""  # noqa: E501

# The wiki entry is appended only when the bundle setting resolves; it must start
# closed so a saved-node restore renders the destination instead of replaying the
# press (which would auto-open the wiki screen at startup).
_WIKI_INDEX_ENTRY = (
    "  MAIN text='Carl Barks Wiki' dest=WikiIndexDestination() press=OPEN_WIKI_INDEX"
    " register=None lazy=False repopulate=False"
)


class TestTopLevelStructure:
    def test_top_level_nodes_in_display_order(self, specs: tuple[NodeSpec, ...]) -> None:
        assert [spec.text for spec in specs] == [
            INTRO_NODE_TEXT,
            THE_STORIES_NODE_TEXT,
            SEARCH_NODE_TEXT,
            READING_NODE_TEXT,
            APPENDIX_NODE_TEXT,
            INDEX_NODE_TEXT,
        ]
        assert all(spec.kind is NodeKind.MAIN for spec in specs)

    def test_intro_subtree(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[0], _INTRO_SNAPSHOT)

    def test_every_article_has_a_node_named_as_the_readers_name_it(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        """One map names an article in the tree and in the readers' bars: no other."""

        def article_names(spec: NodeSpec) -> Iterator[tuple[Titles, str]]:
            if isinstance(spec.destination, ArticleDestination):
                yield spec.destination.article_title, spec.text
            for child in spec.children:
                yield from article_names(child)

        named = dict(name for spec in specs for name in article_names(spec))
        assert named == ARTICLE_TITLE_TEXTS

    def test_stories_group_headers(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[1], _STORIES_SNAPSHOT, max_depth=1)


class TestStoriesSubtree:
    def test_stories_has_three_lists_and_the_explorations(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        stories = specs[1]
        assert len(stories.children) == 4
        assert all(child.kind is NodeKind.STORY_GROUP for child in stories.children)
        assert stories.children[-1].destination == ExplorationsDestination()

    def test_the_explorations_hold_the_nine_screens(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[1].children[3], _EXPLORATIONS_SNAPSHOT)

    def test_the_atlas_is_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        atlas = specs[1].children[3].children[0]
        assert atlas.destination == AtlasDestination()
        assert atlas.press_action is PressAction.OPEN_ATLAS
        assert atlas.children == ()
        assert atlas.lazy_children is None

    def test_the_ledger_is_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        ledger = specs[1].children[3].children[1]
        assert ledger.destination == LedgerDestination()
        assert ledger.press_action is PressAction.OPEN_LEDGER
        assert ledger.children == ()
        assert ledger.lazy_children is None

    def test_the_quotes_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        quotes = specs[1].children[3].children[2]
        assert quotes.destination == QuotesDestination()
        assert quotes.press_action is PressAction.OPEN_QUOTES
        assert quotes.children == ()
        assert quotes.lazy_children is None

    def test_the_characters_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        characters = specs[1].children[3].children[3]
        assert characters.destination == CharactersDestination()
        assert characters.press_action is PressAction.OPEN_CHARACTERS
        assert characters.children == ()
        assert characters.lazy_children is None

    def test_the_sound_effects_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        sound_effects = specs[1].children[3].children[4]
        assert sound_effects.destination == SoundEffectsDestination()
        assert sound_effects.press_action is PressAction.OPEN_SOUND_EFFECTS
        assert sound_effects.children == ()
        assert sound_effects.lazy_children is None

    def test_the_signs_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        signs = specs[1].children[3].children[5]
        assert signs.destination == SignsDestination()
        assert signs.press_action is PressAction.OPEN_SIGNS
        assert signs.children == ()
        assert signs.lazy_children is None

    def test_the_splashes_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        splashes = specs[1].children[3].children[6]
        assert splashes.destination == SplashesDestination()
        assert splashes.press_action is PressAction.OPEN_SPLASHES
        assert splashes.children == ()
        assert splashes.lazy_children is None

    def test_the_silhouettes_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        silhouettes = specs[1].children[3].children[7]
        assert silhouettes.destination == SilhouettesDestination()
        assert silhouettes.press_action is PressAction.OPEN_SILHOUETTES
        assert silhouettes.children == ()
        assert silhouettes.lazy_children is None

    def test_the_irregular_panels_are_a_row_with_nothing_under_it_that_opens_its_screen(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        irregular_panels = specs[1].children[3].children[8]
        assert irregular_panels.destination == IrregularPanelsDestination()
        assert irregular_panels.press_action is PressAction.OPEN_IRREGULAR_PANELS
        assert irregular_panels.children == ()
        assert irregular_panels.lazy_children is None

    @pytest.mark.parametrize(
        ("missing", "gone"),
        [
            ("get_characters_file", CharactersDestination()),
            ("get_sound_effects_file", SoundEffectsDestination()),
            ("get_signs_file", SignsDestination()),
            ("get_splashes_file", SplashesDestination()),
            ("get_silhouettes_file", SilhouettesDestination()),
            ("get_irregular_panels_file", IrregularPanelsDestination()),
        ],
    )
    def test_a_data_pack_without_a_walls_file_has_no_row_for_it(
        self,
        reader_settings: MagicMock,
        title_lists: dict[str, list[FantaComicBookInfo]],
        tmp_path: Path,
        missing: str,
        gone: Destination,
    ) -> None:
        getattr(reader_settings.sys_file_paths, missing).return_value = tmp_path / "none.zip"
        explorations = _build_specs(reader_settings, title_lists)[1].children[3]
        walls = (
            CharactersDestination(),
            SoundEffectsDestination(),
            SignsDestination(),
            SplashesDestination(),
            SilhouettesDestination(),
            IrregularPanelsDestination(),
        )
        assert [each.destination for each in explorations.children] == [
            AtlasDestination(),
            LedgerDestination(),
            QuotesDestination(),
            *(wall for wall in walls if wall != gone),
        ]

    def test_chrono_year_ranges(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[1].children[0], _CHRONO_SNAPSHOT)
        assert len(specs[1].children[0].children) == len(CHRONO_YEAR_RANGES)

    def test_chrono_lazy_title_rows_match_expected_counts(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        chrono = specs[1].children[0]
        first_range_spec = chrono.children[0]

        assert first_range_spec.lazy_children is not None
        title_rows = first_range_spec.lazy_children()

        expected = get_num_comic_book_titles(CHRONO_YEAR_RANGES[0], include_one_pagers=False)
        assert len(title_rows) == expected
        assert all(row.kind is NodeKind.TITLE_ROW for row in title_rows)
        assert all(row.fanta_info is not None for row in title_rows)

    def test_series_subtree(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[1].children[1], _SERIES_SNAPSHOT)

    def test_series_subtree_matches_the_configured_year_ranges(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        """The snapshot above is a literal; check it still tracks the range constants."""
        by_name = {
            spec.destination.series_name: spec  # ty: ignore[missing-attribute]
            for spec in specs[1].children[1].children
        }

        assert len(by_name) == 9
        assert len(by_name[SERIES_CS].children) == len(CS_YEAR_RANGES)
        assert len(by_name[SERIES_USA].children) == len(US_YEAR_RANGES)
        assert len(by_name[SERIES_ONE_PAGERS].children) == len(ONE_PAGER_YEAR_RANGES)
        assert len(by_name[SERIES_COVERS].children) == len(COVER_YEAR_RANGES)

    @pytest.mark.parametrize(
        "series_name",
        [SERIES_ONE_PAGERS, SERIES_COVERS, SERIES_CS, SERIES_USA],
        ids=["one_pagers", "covers", "cs", "us"],
    )
    def test_year_range_groups_defer_real_title_rows(
        self, specs: tuple[NodeSpec, ...], series_name: str
    ) -> None:
        """Each year-range group carries its own titles into its lazy rows.

        The rows are built by a `partial` closed over the range's title list, so the
        wrong list (or none at all) only shows up when the node is actually expanded.
        """
        by_name = {
            spec.destination.series_name: spec  # ty: ignore[missing-attribute]
            for spec in specs[1].children[1].children
        }
        series = by_name[series_name]

        assert series.lazy_children is None
        total_rows = 0
        for child in series.children:
            assert child.lazy_children is not None
            rows = child.lazy_children()
            assert all(row.kind is NodeKind.TITLE_ROW for row in rows)
            assert all(row.fanta_info is not None for row in rows)
            total_rows += len(rows)

        assert total_rows > 0

    def test_one_pager_and_cover_groups_hold_every_title(
        self, specs: tuple[NodeSpec, ...], title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        """The year-range groups partition the whole series — nothing is dropped."""
        series = specs[1].children[1]
        by_name = {
            spec.destination.series_name: spec  # ty: ignore[missing-attribute]
            for spec in series.children
        }

        def group_rows(group: NodeSpec) -> tuple[NodeSpec, ...]:
            assert group.lazy_children is not None
            return group.lazy_children()

        for series_name in (SERIES_ONE_PAGERS, SERIES_COVERS):
            node = by_name[series_name]
            grouped = sum(len(group_rows(child)) for child in node.children)
            assert grouped == len(title_lists[series_name])

        final_cover_group = by_name[SERIES_COVERS].children[-1]
        undated = [
            row
            for row in group_rows(final_cover_group)
            if row.fanta_info is not None and row.fanta_info.comic_book_info.submitted_year == -1
        ]
        # Derived from BARKS_COVERS order - see TestGroupRanges in
        # test_collection_page_groups.py before editing this count.
        assert len(undated) == 0

    def test_simple_series_defer_their_title_rows(self, specs: tuple[NodeSpec, ...]) -> None:
        series = specs[1].children[1]
        by_name = {
            spec.destination.series_name: spec  # ty: ignore[missing-attribute]
            for spec in series.children
        }

        dda = by_name[SERIES_DDA]
        assert dda.children == ()
        assert dda.lazy_children is not None
        title_rows = dda.lazy_children()
        assert len(title_rows) > 0
        assert all(row.kind is NodeKind.TITLE_ROW for row in title_rows)

    def test_categories_cover_all_tag_categories(self, specs: tuple[NodeSpec, ...]) -> None:
        categories = specs[1].children[2]
        assert len(categories.children) == len(TagCategories)

    def test_favourites_category_subtree(self, specs: tuple[NodeSpec, ...]) -> None:
        """One category in full, to pin the category → tag nesting and label format."""
        favourites = next(
            spec
            for spec in specs[1].children[2].children
            if spec.destination == CategoryDestination(category=TagCategories.FAVOURITES.value)
        )
        _assert_snapshot(favourites, _FAVOURITES_CATEGORY_SNAPSHOT)

    def test_every_category_node_matches_its_destination(self, specs: tuple[NodeSpec, ...]) -> None:
        """Every node in the Categories subtree is labelled from its own destination.

        The subtree is far too large to snapshot, but each node's text is derived
        mechanically from its destination, so the relationship can be asserted for all
        of them at once — which is what pins the markup helpers and their arguments.
        """
        categories = specs[1].children[2]
        seen = {"category": 0, "group": 0, "tag": 0}

        def check(spec: NodeSpec) -> None:
            assert spec.kind is NodeKind.STORY_GROUP
            destination = spec.destination

            if isinstance(destination, CategoryDestination):
                seen["category"] += 1
                assert spec.text == f"[b]{destination.category}[/b]"
                assert spec.lazy_children is None
            elif isinstance(destination, TagGroupDestination):
                seen["group"] += 1
                assert spec.text == f"[b]{destination.tag_group.value}[/b]"
                members = BARKS_TAG_GROUPS[destination.tag_group]
                # Only the one-off characters, by far the most rows, wait to be opened.
                children = spec.children
                if destination.tag_group in ONE_OFF_CHARACTER_LETTERS:
                    assert children == ()
                    assert spec.lazy_children is not None
                    assert spec.lazy_tags == tuple(members)
                    children = spec.lazy_children()
                else:
                    assert spec.lazy_children is None
                    assert spec.lazy_tags == ()
                # A group node is only useful if it holds the group's tags.
                assert len(children) == len(members)
                for child in children:
                    check(child)
                return
            elif isinstance(destination, TagDestination):
                seen["tag"] += 1
                # Favourites are patched to an empty list by the `specs` fixture. The
                # count is of the titles in the Fanta collection, as the rows are.
                num_titles = (
                    0
                    if destination.tag is Tags.PERSONAL_FAVOURITES
                    else sum(
                        get_fanta_info(t) is not None
                        for t in get_sorted_tagged_titles(destination.tag)
                    )
                )
                assert spec.text == f"[b]{destination.tag.value}[/b] [i]({num_titles})[/i]"
                if destination.tag in TAG_YEAR_RANGES:
                    assert spec.lazy_children is None
                    assert all(child.kind is NodeKind.YEAR_RANGE for child in spec.children)
                else:
                    assert spec.lazy_children is not None
                return  # the rows (or year groups) under a tag are not category nodes
            else:
                pytest.fail(f"unexpected destination in Categories subtree: {destination!r}")

            for child in spec.children:
                check(child)

        for category in categories.children:
            check(category)

        # The traversal actually reached all three node kinds.
        assert all(count > 0 for count in seen.values()), seen

    def test_tag_specs_have_destinations_and_lazy_rows(self, specs: tuple[NodeSpec, ...]) -> None:
        tag_spec = _find_tag_spec(specs, Tags.AIRPLANES)
        assert tag_spec.lazy_children is not None
        title_rows = tag_spec.lazy_children()
        assert 0 < len(title_rows) <= len(get_sorted_tagged_titles(Tags.AIRPLANES))
        assert all(row.fanta_info is not None for row in title_rows)

    def test_a_tag_label_counts_the_titles_its_rows_show(self, specs: tuple[NodeSpec, ...]) -> None:
        """Daisy is tagged on titles outside the Fanta collection: the rows skip them."""
        tagged = get_sorted_tagged_titles(Tags.DAISY)
        in_collection = [t for t in tagged if get_fanta_info(t) is not None]
        assert len(in_collection) < len(tagged)
        tag_spec = _find_tag_spec(specs, Tags.DAISY)
        assert tag_spec.lazy_children is not None
        rows = tag_spec.lazy_children()
        assert len(rows) == len(in_collection)
        assert tag_spec.text == get_markup_text_with_num_titles(Tags.DAISY.value, len(rows))

    def test_a_tag_s_row_notes_a_story_its_character_is_heard_only_in(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        tag_spec = _find_tag_spec(specs, Tags.DAISY)
        assert tag_spec.lazy_children is not None
        notes = {
            row.fanta_info.comic_book_info.title: row.note
            for row in tag_spec.lazy_children()
            if row.fanta_info is not None
        }
        assert notes[Titles.SINGAPORE_JOE] == "heard only"
        assert notes[Titles.DONALDS_PARTY] == ""


def _every_spec(specs: Iterable[NodeSpec]) -> Iterator[NodeSpec]:
    """Walk the whole tree, the rows a node makes on opening too."""
    for spec in specs:
        yield spec
        yield from _every_spec(spec.children)
        if spec.lazy_children is not None:
            yield from _every_spec(spec.lazy_children())


def test_no_node_but_a_title_row_goes_to_a_title(specs: tuple[NodeSpec, ...]) -> None:
    """`NavigationModel.is_title` tells a title row by its destination alone.

    A row's `TitleDestination` is its widget's to make (`TitleTreeViewNode`), so no
    spec carries one; a group that did would be taken for a title row.
    """
    every_spec = list(_every_spec(specs))
    assert any(spec.kind is NodeKind.TITLE_ROW for spec in every_spec)
    for spec in every_spec:
        assert not isinstance(spec.destination, TitleDestination), spec.text
        if spec.kind is NodeKind.TITLE_ROW:
            assert spec.destination is None
            assert spec.fanta_info is not None


def _find_tag_spec(specs: tuple[NodeSpec, ...], tag: Tags) -> NodeSpec:
    """Return the Categories subtree's node for a tag."""

    def find(spec: NodeSpec) -> NodeSpec | None:
        if spec.destination == TagDestination(tag=tag):
            return spec
        return next((found for child in spec.children if (found := find(child))), None)

    found = find(specs[1].children[2])
    assert found is not None, tag
    return found


class TestTagYearRanges:
    @pytest.mark.parametrize("tag", list(TAG_YEAR_RANGES))
    def test_a_long_tag_is_split_into_its_year_ranges(
        self, specs: tuple[NodeSpec, ...], tag: Tags
    ) -> None:
        tag_spec = _find_tag_spec(specs, tag)
        # The groups are made at startup, so a title outside them fails there.
        assert tag_spec.lazy_children is None
        groups = tag_spec.children
        assert [group.destination for group in groups] == [
            TagYearRangeDestination(tag=tag, start=start, end=end)
            for start, end in TAG_YEAR_RANGES[tag]
        ]

        titles: list[Titles] = []
        for group, (start, end) in zip(groups, TAG_YEAR_RANGES[tag], strict=True):
            assert group.kind is NodeKind.YEAR_RANGE
            assert isinstance(group.destination, TagYearRangeDestination)
            assert group.destination.kind is YearRangeKind.TAG
            assert group.lazy_children is not None
            rows = group.lazy_children()
            infos = [row.fanta_info for row in rows if row.fanta_info is not None]
            assert len(infos) == len(rows) > 0
            assert all(start <= info.comic_book_info.submitted_year <= end for info in infos)
            range_str = FilteredTitleLists.get_range_str((start, end))
            assert group.text == f"[b]{range_str}[/b] [i]({len(rows)})[/i]"
            titles.extend(info.comic_book_info.title for info in infos)

        # Every tagged title once, in the tag's chronological order.
        assert titles == get_sorted_tagged_titles(tag)

    def test_a_title_outside_every_range_fails_loudly(self) -> None:
        titles = get_sorted_tagged_titles(Tags.SPLASH_FULL)
        with (
            patch.dict(TAG_YEAR_RANGES, {Tags.SPLASH_FULL: ((1947, 1952),)}),
            pytest.raises(AssertionError, match="year-range groups hold"),
        ):
            _tag_year_range_specs(Tags.SPLASH_FULL, _fanta_infos(titles))

    def test_any_other_tag_lists_its_titles_directly(self, specs: tuple[NodeSpec, ...]) -> None:
        assert Tags.AWFULTONIANS not in TAG_YEAR_RANGES
        tag_spec = _find_tag_spec(specs, Tags.AWFULTONIANS)
        assert tag_spec.lazy_children is not None
        assert all(row.kind is NodeKind.TITLE_ROW for row in tag_spec.lazy_children())


def _reading_in_the_whole_tree(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> NodeSpec:
    return build_reader_tree_spec(reader_settings, title_lists, include_one_pagers_in_chrono=False)[
        3
    ]


def _reading_alone(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> NodeSpec:
    # Built first, with no My Picks node before it to have read the picks.
    builder = barks_reader.core.navigation.tree_spec._SpecBuilder(  # noqa: SLF001
        reader_settings, title_lists, include_one_pagers_in_chrono=False
    )
    return builder.reading_spec()


@pytest.mark.parametrize("build_reading", [_reading_in_the_whole_tree, _reading_alone])
def test_from_favourites_draws_on_the_reader_s_own_picks(
    reader_settings: MagicMock,
    title_lists: dict[str, list[FantaComicBookInfo]],
    build_reading: Callable[[MagicMock, dict[str, list[FantaComicBookInfo]]], NodeSpec],
) -> None:
    """The category's title list is an import-time snapshot: the picks must reach it."""
    at_import = BARKS_TAG_CATEGORIES_TITLES[TagCategories.FAVOURITES]
    pick = next(t for t in Titles if t not in at_import and get_fanta_info(t) is not None)
    with (
        patch.object(
            barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[pick]
        ),
        patch.dict(barks_tags.BARKS_TAGGED_TITLES),
        patch.dict(barks_tags.BARKS_TAG_CATEGORIES_TITLES),
        patch.dict(barks_tags.BARKS_TAG_GROUPS_TITLES),
    ):
        reading = build_reading(reader_settings, title_lists)
    choose_for_me = reading.children[1]
    from_favourites = next(
        c
        for c in choose_for_me.children
        if c.destination == RandomTitlesDestination(category=TagCategories.FAVOURITES)
    )
    assert isinstance(from_favourites.lazy_children, partial)
    pool = from_favourites.lazy_children.args[0]
    assert pick in {info.comic_book_info.title for info in pool}


class TestCharacterRandomNodes:
    def test_every_character_node_has_titles_enough_for_fresh_re_rolls(self) -> None:
        for _text, tag in _CHARACTER_RANDOM_NODES:
            in_collection = [t for t in get_sorted_tagged_titles(tag) if get_fanta_info(t)]
            assert len(in_collection) >= MIN_CHARACTER_TITLES, tag

    def test_a_character_with_just_enough_titles_is_built(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        """The minimum is inclusive: the thinnest character, at exactly the minimum, builds."""
        thinnest = min(
            len([t for t in get_sorted_tagged_titles(tag) if get_fanta_info(t)])
            for _text, tag in _CHARACTER_RANDOM_NODES
        )
        with patch.object(barks_reader.core.navigation.tree_spec, "MIN_CHARACTER_TITLES", thinnest):
            _build_specs(reader_settings, title_lists)

    def test_a_character_with_too_few_titles_fails_at_startup(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        thin_tag = min(Tags, key=lambda t: len(get_sorted_tagged_titles(t)))
        assert len(get_sorted_tagged_titles(thin_tag)) < MIN_CHARACTER_TITLES
        with (
            patch.object(
                barks_reader.core.navigation.tree_spec,
                "_CHARACTER_RANDOM_NODES",
                (("With Nobody", thin_tag),),
            ),
            pytest.raises(AssertionError, match="too few titles for a random node"),
        ):
            _build_specs(reader_settings, title_lists)


class TestContinueReading:
    """The stories whose latest read stopped inside them, asked for at each expansion."""

    @staticmethod
    def _rows_of(specs: tuple[NodeSpec, ...]) -> tuple[NodeSpec, ...]:
        node = specs[3].children[0]
        assert node.text == CONTINUE_READING_NODE_TEXT
        assert node.destination == ContinueReadingDestination()
        assert node.lazy_children is not None
        return node.lazy_children()

    def test_it_is_made_again_on_every_expansion(self, specs: tuple[NodeSpec, ...]) -> None:
        node = specs[3].children[0]

        assert node.kind is NodeKind.STORY_GROUP
        assert node.repopulate_on_expand
        assert not node.children

    def test_with_nothing_left_mid_way_it_says_so(self, specs: tuple[NodeSpec, ...]) -> None:
        assert self._rows_of(specs) == (
            NodeSpec(kind=NodeKind.INTRO_TEXT, text=NOTHING_TO_CONTINUE_TEXT),
        )

    def test_it_lists_the_stories_left_mid_way_in_the_order_given(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        states = [ReadStates()]
        specs = _build_specs(reader_settings, title_lists, lambda: states[0])
        # Asked for when the node opens, not when the tree is built.
        states[0] = ReadStates(left_mid_way=("Vacation Time", "Lost in the Andes!"))

        rows = self._rows_of(specs)

        assert [row.kind for row in rows] == [NodeKind.TITLE_ROW, NodeKind.TITLE_ROW]
        assert [row.fanta_info.comic_book_info.title for row in rows if row.fanta_info] == [
            Titles.VACATION_TIME,
            Titles.LOST_IN_THE_ANDES,
        ]

    def test_a_title_the_app_does_not_know_is_left_out(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        read_states = ReadStates(left_mid_way=("No Such Story", "Vacation Time"))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        rows = self._rows_of(specs)

        assert [row.fanta_info.comic_book_info.title for row in rows if row.fanta_info] == [
            Titles.VACATION_TIME
        ]


class TestOnlyNotYetRead:
    """'Choose for me' with its tick on: from the stories neither finished nor left mid-way."""

    @pytest.fixture(autouse=True)
    def _ticked(self, reader_settings: MagicMock) -> None:
        reader_settings.choose_only_unread = True

    @staticmethod
    def _rows_of(specs: tuple[NodeSpec, ...]) -> tuple[NodeSpec, ...]:
        node = specs[3].children[1].children[1]
        assert node.text == SURPRISE_ME_NODE_TEXT
        assert node.lazy_children is not None
        return node.lazy_children()

    def test_the_tick_row_heads_the_nodes_and_starts_as_the_setting_has_it(
        self, reader_settings: MagicMock, specs: tuple[NodeSpec, ...]
    ) -> None:
        tick = specs[3].children[1].children[0]

        assert tick.kind is NodeKind.TICK_BOX
        assert tick.text == ONLY_NOT_YET_READ_NODE_TEXT
        assert tick.destination == OnlyUnreadDestination()
        assert tick.press_action is PressAction.TICK_ONLY_UNREAD
        assert tick.lazy_children is None
        assert tick.ticked is not None
        assert tick.ticked() is True
        reader_settings.choose_only_unread = False
        assert tick.ticked() is False

    def test_the_tick_is_asked_each_time_a_node_opens(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        all_titles = self._all_title_strs(title_lists)
        read_states = ReadStates(finished=frozenset(all_titles[1:]))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        assert len(self._rows_of(specs)) == 1  # the one story not yet read
        reader_settings.choose_only_unread = False
        assert len(self._rows_of(specs)) == NUM_RANDOM_TITLES  # read ones too

    def test_every_node_under_choose_for_me_keeps_to_the_unread(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        """The decades, the favourites and the characters, as well as 'Surprise me'."""
        read_states = ReadStates(finished=frozenset(self._all_title_strs(title_lists)[::2]))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        nodes = specs[3].children[1].children[1:]
        assert len(nodes) == 11
        for node in nodes:
            assert node.lazy_children is not None
            for row in node.lazy_children():
                assert row.fanta_info is not None, node.text
                title_str = row.fanta_info.comic_book_info.get_title_str()
                assert read_states.state_of(title_str) is ReadState.UNREAD, node.text

    def test_a_node_with_all_its_own_stories_read_says_so(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        """A decade's stories all read: that node has none to offer, the others have."""
        forties = RANDOM_TITLE_YEAR_RANGES[0]
        read_states = ReadStates(
            finished=frozenset(
                info.comic_book_info.get_title_str()
                for year in range(forties[0], forties[1] + 1)
                for info in title_lists[str(year)]
            )
        )
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)
        by_text = {node.text: node for node in specs[3].children[1].children}

        from_the_forties = by_text[FROM_THE_1940S_NODE_TEXT].lazy_children
        from_the_fifties = by_text[FROM_THE_1950S_NODE_TEXT].lazy_children
        assert from_the_forties is not None
        assert from_the_fifties is not None
        assert from_the_forties() == (NodeSpec(kind=NodeKind.INTRO_TEXT, text=NOTHING_UNREAD_TEXT),)
        assert len(from_the_fifties()) == NUM_RANDOM_TITLES

    @staticmethod
    def _all_title_strs(title_lists: dict[str, list[FantaComicBookInfo]]) -> list[str]:
        all_years = range(CHRONO_YEAR_RANGES[0][0], CHRONO_YEAR_RANGES[-1][1] + 1)
        return [
            info.comic_book_info.get_title_str()
            for year in all_years
            for info in title_lists[str(year)]
        ]

    def test_it_never_offers_a_finished_story(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        all_titles = self._all_title_strs(title_lists)
        unread = set(all_titles[:3])
        read_states = ReadStates(finished=frozenset(all_titles) - unread)
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        rows = self._rows_of(specs)

        # Fewer unread than a sample holds: all of them, and nothing else.
        assert {
            row.fanta_info.comic_book_info.get_title_str() for row in rows if row.fanta_info
        } == unread
        assert len(rows) == len(unread)

    def test_it_draws_from_every_year_to_the_last(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        all_titles = self._all_title_strs(title_lists)
        read_states = ReadStates(finished=frozenset(all_titles[:-1]))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        [row] = self._rows_of(specs)

        assert row.fanta_info is not None
        assert row.fanta_info.comic_book_info.get_title_str() == all_titles[-1]

    def test_a_story_left_mid_way_is_not_offered_either(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        # 'Continue reading' has it, and here it would be the one row with a mark.
        all_titles = self._all_title_strs(title_lists)
        read_states = ReadStates(finished=frozenset(all_titles[2:]), left_mid_way=(all_titles[0],))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        [row] = self._rows_of(specs)

        assert row.fanta_info is not None
        assert row.fanta_info.comic_book_info.get_title_str() == all_titles[1]

    def test_no_row_it_offers_has_a_read_mark(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        all_titles = self._all_title_strs(title_lists)
        read_states = ReadStates(
            finished=frozenset(all_titles[::2]), left_mid_way=tuple(all_titles[1::3])
        )
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        for _roll in range(20):
            for row in self._rows_of(specs):
                assert row.fanta_info is not None
                title_str = row.fanta_info.comic_book_info.get_title_str()
                assert read_states.state_of(title_str) is ReadState.UNREAD

    def test_with_every_story_finished_or_part_read_it_says_so(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        all_titles = self._all_title_strs(title_lists)
        read_states = ReadStates(finished=frozenset(all_titles[1:]), left_mid_way=(all_titles[0],))
        specs = _build_specs(reader_settings, title_lists, lambda: read_states)

        assert self._rows_of(specs) == (
            NodeSpec(kind=NodeKind.INTRO_TEXT, text=NOTHING_UNREAD_TEXT),
        )

    def test_with_no_history_it_samples_like_surprise_me(self, specs: tuple[NodeSpec, ...]) -> None:
        rows = self._rows_of(specs)

        assert len(rows) == NUM_RANDOM_TITLES
        assert all(row.kind is NodeKind.TITLE_ROW for row in rows)


class TestThisMonth:
    """'<Month> in Barks': the month's stories by each of their two dates."""

    @staticmethod
    def _node_of(specs: tuple[NodeSpec, ...]) -> NodeSpec:
        return specs[3].children[2]

    @staticmethod
    def _titles_of(group: NodeSpec) -> list[Titles]:
        assert group.lazy_children is not None
        return [
            row.fanta_info.comic_book_info.title
            for row in group.lazy_children()
            if row.fanta_info is not None
        ]

    def test_it_is_named_for_the_month_the_tree_was_built_in(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        node = self._node_of(_build_specs(reader_settings, title_lists, today=date(2027, 3, 9)))

        assert node.kind is NodeKind.STORY_GROUP
        assert node.text == "March in Barks"
        assert node.destination == ThisMonthDestination(month=3)
        assert node.press_action is PressAction.TOGGLE_ONLY

    def test_it_has_a_group_for_each_date_with_its_count(self, specs: tuple[NodeSpec, ...]) -> None:
        groups = self._node_of(specs).children

        assert [group.destination for group in groups] == [
            ThisMonthDestination(month=_TODAY.month, dated_by=MonthDate.SUBMITTED),
            ThisMonthDestination(month=_TODAY.month, dated_by=MonthDate.ON_SALE),
        ]
        for group, dated_by in zip(groups, MonthDate, strict=True):
            assert group.kind is NodeKind.STORY_GROUP
            assert not group.repopulate_on_expand
            assert group.text == get_markup_text_with_num_titles(
                get_month_group_heading(dated_by, _TODAY.month), len(self._titles_of(group))
            )

    @pytest.mark.parametrize("dated_by", list(MonthDate))
    def test_a_group_lists_its_month_s_stories_in_order(
        self, specs: tuple[NodeSpec, ...], dated_by: MonthDate
    ) -> None:
        group = self._node_of(specs).children[list(MonthDate).index(dated_by)]

        expected = [info.title for info in get_stories_in_month(dated_by, _TODAY.month)]
        assert expected
        assert self._titles_of(group) == [t for t in expected if get_fanta_info(t)]

    def test_a_story_submitted_on_today_s_date_is_named_above_the_rows(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        andes_info = get_fanta_info(Titles.LOST_IN_THE_ANDES)
        assert andes_info is not None
        andes = andes_info.comic_book_info
        today = date(2027, andes.submitted_month, andes.submitted_day)
        node = self._node_of(_build_specs(reader_settings, title_lists, today=today))
        submitted, on_sale = node.children
        assert submitted.lazy_children is not None
        assert on_sale.lazy_children is not None

        first, second, *_rest = submitted.lazy_children()

        assert first.kind is NodeKind.INTRO_TEXT
        years = 2027 - andes.submitted_year
        assert first.text.replace(SOFT_HYPHEN, "") == (
            f"Submitted {years} years ago today: Lost in the Andes!"
        )
        assert second.kind is NodeKind.TITLE_ROW
        assert all(row.kind is NodeKind.TITLE_ROW for row in on_sale.lazy_children())

    def test_on_a_day_no_story_was_submitted_there_are_only_title_rows(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        submitted = self._node_of(specs).children[0]
        assert submitted.lazy_children is not None

        assert all(row.kind is NodeKind.TITLE_ROW for row in submitted.lazy_children())


class TestReadingSubtree:
    def test_reading_has_choose_for_me_playlists_and_history(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        reading = specs[3]
        assert reading.text == READING_NODE_TEXT
        assert isinstance(reading.destination, ReadingDestination)
        assert all(child.kind is NodeKind.STORY_GROUP for child in reading.children)
        assert [child.text for child in reading.children] == [
            CONTINUE_READING_NODE_TEXT,
            CHOOSE_FOR_ME_NODE_TEXT,
            get_month_node_text(_TODAY.month),
            PLAYLISTS_NODE_TEXT,
            HISTORY_NODE_TEXT,
        ]

    def test_history_destination_and_press_action(self, specs: tuple[NodeSpec, ...]) -> None:
        history = specs[3].children[4]
        assert history.text == HISTORY_NODE_TEXT
        assert isinstance(history.destination, HistoryDestination)
        assert history.register_as is None  # Enter finds its screen by its destination
        assert history.press_action is PressAction.SET_VIEW_STATE
        assert not history.children
        assert history.lazy_children is None

    def test_choose_for_me_filter_nodes(self, specs: tuple[NodeSpec, ...]) -> None:
        choose_for_me = specs[3].children[1]
        assert choose_for_me.text == CHOOSE_FOR_ME_NODE_TEXT
        assert isinstance(choose_for_me.destination, ChooseForMeDestination)

        assert choose_for_me.children[0].kind is NodeKind.TICK_BOX
        expected = [
            (SURPRISE_ME_NODE_TEXT, RandomTitlesDestination()),
            (FROM_THE_1940S_NODE_TEXT, RandomTitlesDestination(RANDOM_TITLE_YEAR_RANGES[0])),
            (FROM_THE_1950S_NODE_TEXT, RandomTitlesDestination(RANDOM_TITLE_YEAR_RANGES[1])),
            (FROM_THE_1960S_NODE_TEXT, RandomTitlesDestination(RANDOM_TITLE_YEAR_RANGES[2])),
            (
                FROM_FAVOURITES_NODE_TEXT,
                RandomTitlesDestination(category=TagCategories.FAVOURITES),
            ),
            (WITH_SCROOGE_NODE_TEXT, RandomTitlesDestination(tag=Tags.SCROOGE_NOT_IN_US)),
            (WITH_GLADSTONE_NODE_TEXT, RandomTitlesDestination(tag=Tags.GLADSTONE_GANDER)),
            (WITH_GYRO_NODE_TEXT, RandomTitlesDestination(tag=Tags.GYRO_GEARLOOSE)),
            (WITH_DAISY_NODE_TEXT, RandomTitlesDestination(tag=Tags.DAISY)),
            (WITH_BEAGLE_BOYS_NODE_TEXT, RandomTitlesDestination(tag=Tags.BEAGLE_BOYS)),
            (WITH_GRANDMA_DUCK_NODE_TEXT, RandomTitlesDestination(tag=Tags.GRANDMA_DUCK)),
        ]
        for spec, (text, destination) in zip(choose_for_me.children[1:], expected, strict=True):
            assert spec.kind is NodeKind.STORY_GROUP
            assert spec.text == text
            assert spec.destination == destination
            assert spec.lazy_children is not None
            assert spec.repopulate_on_expand

    def test_random_title_rows_are_sampled_within_year_bounds(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        all_years = (CHRONO_YEAR_RANGES[0][0], CHRONO_YEAR_RANGES[-1][1])

        for spec in specs[3].children[1].children[1:]:
            assert isinstance(spec.destination, RandomTitlesDestination)
            if spec.destination.tag is not None:
                continue  # Character nodes are covered by the tagged-rows test.

            assert spec.lazy_children is not None
            title_rows = spec.lazy_children()

            assert len(title_rows) == NUM_RANDOM_TITLES
            assert all(row.kind is NodeKind.TITLE_ROW for row in title_rows)

            year_range = spec.destination.year_range or all_years
            submitted_years = []
            chrono_numbers = []
            for row in title_rows:
                assert row.fanta_info is not None
                submitted_years.append(row.fanta_info.comic_book_info.submitted_year)
                chrono_numbers.append(row.fanta_info.fanta_chronological_number)

            assert all(year_range[0] <= year <= year_range[1] for year in submitted_years)
            # Samples are displayed in chronological order.
            assert chrono_numbers == sorted(chrono_numbers)

    def test_character_random_title_rows_are_tagged(self, specs: tuple[NodeSpec, ...]) -> None:
        character_specs = [
            spec
            for spec in specs[3].children[1].children
            if isinstance(spec.destination, RandomTitlesDestination)
            and spec.destination.tag is not None
        ]
        assert len(character_specs) == 6

        for spec in character_specs:
            assert spec.lazy_children is not None
            title_rows = spec.lazy_children()

            assert len(title_rows) == NUM_RANDOM_TITLES
            assert all(row.kind is NodeKind.TITLE_ROW for row in title_rows)

            assert isinstance(spec.destination, RandomTitlesDestination)
            assert spec.destination.tag is not None
            tagged_titles = get_tag_titles(spec.destination.tag)
            chrono_numbers = []
            for row in title_rows:
                assert row.fanta_info is not None
                assert row.fanta_info.comic_book_info.title in tagged_titles
                chrono_numbers.append(row.fanta_info.fanta_chronological_number)

            # Samples are displayed in chronological order.
            assert chrono_numbers == sorted(chrono_numbers)

    def test_each_expansion_resamples(self, specs: tuple[NodeSpec, ...]) -> None:
        surprise_me = specs[3].children[1].children[1]
        assert surprise_me.lazy_children is not None

        tree_spec_module = barks_reader.core.navigation.tree_spec
        with patch.object(
            tree_spec_module.random, "sample", wraps=tree_spec_module.random.sample
        ) as mock_sample:
            surprise_me.lazy_children()
            surprise_me.lazy_children()

        assert mock_sample.call_count == 2


class TestPlaylistsSubtree:
    def test_playlists_node_has_one_child_per_playlist(self, specs: tuple[NodeSpec, ...]) -> None:
        playlists = specs[3].children[3]
        assert playlists.text == PLAYLISTS_NODE_TEXT
        assert isinstance(playlists.destination, PlaylistsDestination)
        assert len(playlists.children) == len(PLAYLISTS)

        for spec, playlist in zip(playlists.children, PLAYLISTS, strict=True):
            assert spec.kind is NodeKind.STORY_GROUP
            assert spec.destination == PlaylistDestination(playlist_id=playlist.playlist_id)
            assert playlist.heading in spec.text
            assert str(len(playlist.titles)) in spec.text
            # Playlists are fixed lists, so they populate once and stay put.
            assert spec.lazy_children is not None
            assert not spec.repopulate_on_expand

    def test_playlist_rows_start_with_the_hyphenated_intro(
        self, specs: tuple[NodeSpec, ...]
    ) -> None:
        for spec, playlist in zip(specs[3].children[3].children, PLAYLISTS, strict=True):
            assert spec.lazy_children is not None
            intro_row = spec.lazy_children()[0]

            assert intro_row.kind is NodeKind.INTRO_TEXT
            assert intro_row.destination is None
            assert intro_row.fanta_info is None
            assert intro_row.text.replace(SOFT_HYPHEN, "") == playlist.intro
            assert SOFT_HYPHEN in intro_row.text

    def test_playlist_titles_keep_their_curated_order(self, specs: tuple[NodeSpec, ...]) -> None:
        for spec, playlist in zip(specs[3].children[3].children, PLAYLISTS, strict=True):
            assert spec.lazy_children is not None
            title_rows = spec.lazy_children()[1:]

            assert all(row.kind is NodeKind.TITLE_ROW for row in title_rows)
            titles = []
            for row in title_rows:
                assert row.fanta_info is not None
                titles.append(row.fanta_info.comic_book_info.title)

            # Deliberately NOT sorted: the author's order is the display order.
            assert titles == list(playlist.titles)


class TestSearchAppendixIndex:
    def test_search_subtree(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[2], _SEARCH_SNAPSHOT)

    def test_appendix_subtree(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[4], _APPENDIX_SNAPSHOT)

    def test_intro_shows_no_history_without_chapters(
        self, reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
    ) -> None:
        specs = _build_specs(reader_settings, title_lists)
        assert INTRO_ILLUSTRATED_HISTORY_TEXT not in [c.text for c in specs[0].children]

    def test_intro_lists_the_history_chapters_found_on_disk(
        self,
        reader_settings: MagicMock,
        title_lists: dict[str, list[FantaComicBookInfo]],
        tmp_path: Path,
    ) -> None:
        root = tmp_path / "illustrated-history"
        for name, title in (("03-learning", "Learning the Medium"), ("00-intro", "Introduction")):
            (root / name).mkdir(parents=True)
            (root / name / "page-001.png").write_bytes(b"")
            (root / name / "document.json").write_text(
                json.dumps({"title": title}), encoding="utf-8"
            )
        (root / "05-empty").mkdir()  # no pages yet: left out
        reader_settings.sys_file_paths.get_illustrated_history_doc_dir.return_value = root
        specs = _build_specs(reader_settings, title_lists)
        intro_texts = [c.text for c in specs[0].children]
        assert (
            intro_texts.index(INTRO_ILLUSTRATED_HISTORY_TEXT)
            == intro_texts.index("By the Numbers") - 1
        )
        history = specs[0].children[intro_texts.index(INTRO_ILLUSTRATED_HISTORY_TEXT)]
        assert history.destination == IllustratedHistoryDestination()
        assert history.kind is NodeKind.MAIN
        assert all(c.kind is NodeKind.MAIN for c in history.children)
        assert [(c.text, c.press_action) for c in history.children] == [
            ("Introduction", PressAction.OPEN_DOCUMENT),
            ("Learning the Medium", PressAction.OPEN_DOCUMENT),
        ]
        assert history.children[1].destination == DocumentDestination(
            view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
            doc_dir=root / "03-learning",
            title="Learning the Medium",
            chapters=(
                DocumentChapter(root / "00-intro", "Introduction"),
                DocumentChapter(root / "03-learning", "Learning the Medium"),
            ),
        )

    @pytest.mark.parametrize("folder_is_there", [False, True])
    def test_the_appendix_shows_no_essay_without_its_pages(
        self,
        reader_settings: MagicMock,
        title_lists: dict[str, list[FantaComicBookInfo]],
        tmp_path: Path,
        folder_is_there: bool,
    ) -> None:
        doc_dir = tmp_path / "why-uncensored"
        if folder_is_there:
            doc_dir.mkdir()
        reader_settings.sys_file_paths.get_why_uncensored_doc_dir.return_value = doc_dir

        appendix = _build_specs(reader_settings, title_lists)[4]

        _assert_snapshot(appendix, _APPENDIX_SNAPSHOT)

    def test_the_appendix_has_the_essay_just_before_the_censorship_fixes(
        self,
        reader_settings: MagicMock,
        title_lists: dict[str, list[FantaComicBookInfo]],
        tmp_path: Path,
    ) -> None:
        (tmp_path / "page-1.jpg").write_bytes(b"")
        reader_settings.sys_file_paths.get_why_uncensored_doc_dir.return_value = tmp_path

        rows = _build_specs(reader_settings, title_lists)[4].children

        texts = [row.text for row in rows]
        essay = rows[texts.index("Why Uncensored?")]
        assert texts.index("Censorship Fixes and Other Changes") == rows.index(essay) + 1
        assert essay.destination == WhyUncensoredDocDestination()
        assert essay.press_action is PressAction.OPEN_WHY_UNCENSORED_DOC

    def test_index_without_wiki_bundle(self, specs: tuple[NodeSpec, ...]) -> None:
        _assert_snapshot(specs[5], _INDEX_SNAPSHOT)

    def test_index_with_wiki_bundle(
        self, title_lists: dict[str, list[FantaComicBookInfo]], tmp_path: Path
    ) -> None:
        settings = MagicMock()
        settings.wiki_bundle_dir = "/a/wiki/bundle"
        _without_history(settings, tmp_path)

        with (
            patch.object(
                barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]
            ),
            patch.object(
                barks_reader.core.navigation.tree_spec,
                "special_case_personal_favourites_tag_update",
            ),
        ):
            specs = build_reader_tree_spec(
                settings, title_lists, include_one_pagers_in_chrono=False
            )

        # Same tree as without the bundle, plus the wiki entry appended last.
        _assert_snapshot(specs[5], _INDEX_SNAPSHOT + _WIKI_INDEX_ENTRY + "\n")


def _info_with_issue(issue_number: int, issue_name: Issues = Issues.US) -> MagicMock:
    info = MagicMock()
    info.comic_book_info.issue_number = issue_number
    info.comic_book_info.issue_name = issue_name
    return info


class TestYearRangeExtraText:
    """The per-kind label suffix. Pure functions over the range's title list."""

    def test_cs_extra_text_spans_first_to_last_issue(self) -> None:
        titles = [_info_with_issue(n, Issues.CS) for n in (95, 31, 79)]
        assert _get_cs_year_range_extra_text(titles) == "WDCS 31-95"  # ty: ignore[invalid-argument-type]

    def test_cs_extra_text_ignores_non_wdcs_issues(self) -> None:
        """The Comics and Stories series admits only numbered WDCS issues.

        `test_comics_and_stories_series_is_all_wdcs` enforces that on the data; the
        filter here stops a stray from quietly widening the label if one ever slips in.
        """
        titles = [_info_with_issue(31, Issues.CS), _info_with_issue(1, Issues.FG)]
        assert _get_cs_year_range_extra_text(titles) == "WDCS 31-31"  # ty: ignore[invalid-argument-type]

    def test_cs_extra_text_is_empty_without_a_wdcs_issue(self) -> None:
        assert _get_cs_year_range_extra_text([_info_with_issue(1, Issues.FG)]) == ""

    def test_count_extra_text_is_the_title_count(self) -> None:
        assert _get_count_extra_text([_info_with_issue(1)] * 43) == "43"
        assert _get_count_extra_text([]) == "0"

    def test_us_extra_text_spans_first_to_last_issue(self) -> None:
        titles = [_info_with_issue(n) for n in (24, 11, 38)]
        assert _get_us_year_range_extra_text(titles) == "US 11-38"  # ty: ignore[invalid-argument-type]

    @pytest.mark.parametrize(
        ("fc_issue_num", "expected_us_number"),
        [
            pytest.param(US_1_FC_ISSUE_NUM, 1, id="us_1"),
            pytest.param(US_2_FC_ISSUE_NUM, 2, id="us_2"),
            pytest.param(US_3_FC_ISSUE_NUM, 3, id="us_3"),
        ],
    )
    def test_us_extra_text_remaps_the_four_color_issues(
        self, fc_issue_num: int, expected_us_number: int
    ) -> None:
        """The first three Uncle Scrooges shipped as Four Color issues.

        Their real issue numbers are in the hundreds, so without the remap they would
        sort last and the label would read e.g. 'US 4-386' instead of 'US 1-4'.
        """
        titles = [_info_with_issue(fc_issue_num, Issues.FC), _info_with_issue(4)]
        assert _get_us_year_range_extra_text(titles) == f"US {expected_us_number}-4"  # ty: ignore[invalid-argument-type]

    def test_us_extra_text_ignores_dell_giants(self) -> None:
        """Some Uncle Scrooge Adventures ran in Dell Giants, not in a numbered Uncle Scrooge.

        'The Fantastic River Race' (Uncle Scrooge Goes to Disneyland) and 'The Forbidium
        Money Bin' (Disneyland Birthday Party) are both issue #1 of their own one-shot, so
        counting them would drag the lower bound of every range they fall in down to 1.
        """
        titles = [
            _info_with_issue(11),
            _info_with_issue(1, Issues.USGTD),
            _info_with_issue(1, Issues.DIBP),
            _info_with_issue(23),
        ]
        assert _get_us_year_range_extra_text(titles) == "US 11-23"  # ty: ignore[invalid-argument-type]

    def test_us_extra_text_is_empty_without_a_numbered_issue(self) -> None:
        titles = [_info_with_issue(1, Issues.USGTD)]
        assert _get_us_year_range_extra_text(titles) == ""  # ty: ignore[invalid-argument-type]


def test_random_titles_sample_from_the_whole_chronological_span(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> None:
    """'Surprise me' draws from every chronological year range, not a subset."""
    with (
        patch.object(barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]),
        patch.object(
            barks_reader.core.navigation.tree_spec,
            "special_case_personal_favourites_tag_update",
        ),
        patch.object(
            barks_reader.core.navigation.tree_spec.random, "sample", return_value=[]
        ) as mock_sample,
    ):
        specs = build_reader_tree_spec(
            reader_settings, title_lists, include_one_pagers_in_chrono=False
        )
        surprise_me = specs[3].children[1].children[1]
        assert surprise_me.lazy_children is not None
        surprise_me.lazy_children()

    expected_pool = sum(
        len(title_lists[str(year)])
        for year in range(CHRONO_YEAR_RANGES[0][0], CHRONO_YEAR_RANGES[-1][1] + 1)
    )
    pool = mock_sample.call_args.args[0]
    assert len(pool) == expected_pool


def test_chrono_includes_one_pagers_when_asked(reader_settings: MagicMock) -> None:
    """The other half of the `include_one_pagers_in_chrono` switch.

    The flag has to reach `get_num_comic_book_titles` for the chronological node's
    row-count assert to agree with title lists built the same way — and the resulting
    year ranges genuinely hold more titles than the default build does.
    """
    with_one_pagers = FilteredTitleLists(include_one_pagers_in_chrono=True).get_title_lists()

    with (
        patch.object(barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]),
        patch.object(
            barks_reader.core.navigation.tree_spec,
            "special_case_personal_favourites_tag_update",
        ),
    ):
        specs = build_reader_tree_spec(
            reader_settings, with_one_pagers, include_one_pagers_in_chrono=True
        )

    chrono = specs[1].children[0]
    for year_range, spec in zip(CHRONO_YEAR_RANGES, chrono.children, strict=True):
        assert spec.lazy_children is not None
        assert len(spec.lazy_children()) == get_num_comic_book_titles(
            year_range, include_one_pagers=True
        )


def test_one_pagers_are_excluded_from_chrono_by_default(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> None:
    """`title_lists` here was built with one-pagers excluded.

    The chronological node asserts its row count against `get_num_comic_book_titles`,
    so a default of `True` would trip that assert rather than build the tree.
    """
    with (
        patch.object(barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]),
        patch.object(
            barks_reader.core.navigation.tree_spec,
            "special_case_personal_favourites_tag_update",
        ),
    ):
        # No exception expected.
        build_reader_tree_spec(reader_settings, title_lists)


def test_favourites_tag_uses_the_favourites_file(
    reader_settings: MagicMock, title_lists: dict[str, list[FantaComicBookInfo]]
) -> None:
    with (
        patch.object(
            barks_reader.core.navigation.tree_spec, "read_title_list", return_value=[]
        ) as mock_read,
        patch.object(
            barks_reader.core.navigation.tree_spec,
            "special_case_personal_favourites_tag_update",
        ) as mock_special_case,
    ):
        build_reader_tree_spec(reader_settings, title_lists, include_one_pagers_in_chrono=False)

    if Tags.PERSONAL_FAVOURITES in _all_category_tags():
        # Read from the configured favourites file specifically — not some other path.
        mock_read.assert_called_once_with(
            reader_settings.sys_file_paths.get_favourite_titles_path.return_value
        )
        mock_special_case.assert_called_once_with([])


def _all_category_tags() -> set[Tags]:
    tags: set[Tags] = set()

    def collect(items: list) -> None:
        for item in items:
            if isinstance(item, Tags):
                tags.add(item)
            elif isinstance(item, TagGroups):
                collect(BARKS_TAG_GROUPS[item])

    for category_items in BARKS_TAG_CATEGORIES.values():
        collect(list(category_items))

    return tags


def test_fanta_infos_skips_titles_outside_the_collection_and_keeps_the_order() -> None:
    titles = [Titles.VICTORY_GARDEN_THE, Titles.HALL_OF_THE_MERMAID_QUEEN, Titles.MIXED_UP_MIXER]
    assert get_fanta_info(Titles.HALL_OF_THE_MERMAID_QUEEN) is None
    infos = _fanta_infos(titles)
    assert [info.comic_book_info.title for info in infos] == [
        Titles.VICTORY_GARDEN_THE,
        Titles.MIXED_UP_MIXER,
    ]
