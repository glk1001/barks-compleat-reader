"""Declarative spec for the reader's navigation tree.

`build_reader_tree_spec` composes the entire tree — node texts, destinations,
press behavior, registration hooks, and lazily-created title rows — as pure
data, with no Kivy involvement. `ui.reader_tree_builder.ReaderTreeBuilder`
walks the returned specs and instantiates the tree-view widgets.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from functools import partial
from typing import TYPE_CHECKING, assert_never

from barks_fantagraphics.barks_tags import (
    BARKS_TAG_CATEGORIES,
    BARKS_TAG_CATEGORIES_TITLES,
    BARKS_TAG_GROUPS,
    ONE_OFF_CHARACTER_LETTERS,
    TagCategories,
    TagGroups,
    Tags,
    get_all_tags_in_tag_category,
    get_sorted_tagged_titles,
    special_case_personal_favourites_tag_update,
)
from barks_fantagraphics.barks_titles import STR_TITLE_TO_ENUM, US_ISSUE_AS_FC_ISSUE, Titles
from barks_fantagraphics.comic_issues import SHORT_ISSUE_NAME, Issues
from barks_fantagraphics.fanta_comics_info import (
    SERIES_COVERS,
    SERIES_CS,
    SERIES_DDA,
    SERIES_DDS,
    SERIES_GG,
    SERIES_MISC,
    SERIES_ONE_PAGERS,
    SERIES_USA,
    SERIES_USS,
    FantaComicBookInfo,
    get_fanta_info,
    get_num_comic_book_titles,
)

from barks_reader.core.document_chapters import find_document_chapters, has_page_images
from barks_reader.core.filtered_title_lists import FilteredTitleLists
from barks_reader.core.playlists import PLAYLISTS, Playlist, get_playlist_title_infos
from barks_reader.core.read_state import ReadState, ReadStates
from barks_reader.core.reader_consts_and_types import (
    ALL_SEARCH_NODE_TEXT,
    APPENDIX_CENSORSHIP_FIXES_NODE_TEXT,
    APPENDIX_NODE_TEXT,
    APPENDIX_STATISTICS_NODE_TEXT,
    APPENDIX_WHY_UNCENSORED_NODE_TEXT,
    ARTICLE_TITLE_TEXTS,
    ATLAS_NODE_TEXT,
    CATEGORIES_NODE_TEXT,
    CHARACTERS_NODE_TEXT,
    CHOOSE_FOR_ME_NODE_TEXT,
    CHRONO_YEAR_RANGES,
    CHRONOLOGICAL_NODE_TEXT,
    CONTINUE_READING_NODE_TEXT,
    COVER_YEAR_RANGES,
    CS_YEAR_RANGES,
    EXPLORATIONS_NODE_TEXT,
    FROM_FAVOURITES_NODE_TEXT,
    FROM_THE_1940S_NODE_TEXT,
    FROM_THE_1950S_NODE_TEXT,
    FROM_THE_1960S_NODE_TEXT,
    HISTORY_NODE_TEXT,
    INDEX_LOCATIONS_TEXT,
    INDEX_MAIN_TEXT,
    INDEX_NAMES_TEXT,
    INDEX_NODE_TEXT,
    INDEX_SPEECH_TEXT,
    INDEX_SPEECH_WORDS_TEXT,
    INDEX_WIKI_TEXT,
    INTRO_BY_THE_NUMBERS_TEXT,
    INTRO_COMPLEAT_BARKS_READER_TEXT,
    INTRO_HOW_TO_TEXT,
    INTRO_ILLUSTRATED_HISTORY_TEXT,
    INTRO_NODE_TEXT,
    IRREGULAR_PANELS_NODE_TEXT,
    LEDGER_NODE_TEXT,
    NOTHING_TO_CONTINUE_TEXT,
    NOTHING_UNREAD_TEXT,
    ONE_PAGER_YEAR_RANGES,
    ONLY_NOT_YET_READ_NODE_TEXT,
    PLAYLISTS_NODE_TEXT,
    QUOTES_NODE_TEXT,
    RANDOM_TITLE_YEAR_RANGES,
    READING_NODE_TEXT,
    SEARCH_NODE_TEXT,
    SERIES_NODE_TEXT,
    SIGNS_NODE_TEXT,
    SILHOUETTES_NODE_TEXT,
    SOUND_EFFECTS_NODE_TEXT,
    SPLASHES_NODE_TEXT,
    SURPRISE_ME_NODE_TEXT,
    TAG_SEARCH_NODE_TEXT,
    THE_STORIES_NODE_TEXT,
    TITLE_SEARCH_NODE_TEXT,
    US_YEAR_RANGES,
    WITH_BEAGLE_BOYS_NODE_TEXT,
    WITH_DAISY_NODE_TEXT,
    WITH_GLADSTONE_NODE_TEXT,
    WITH_GRANDMA_DUCK_NODE_TEXT,
    WITH_GYRO_NODE_TEXT,
    WITH_SCROOGE_NODE_TEXT,
    WORD_SEARCH_NODE_TEXT,
)
from barks_reader.core.reader_formatter import (
    escape_editorial_brackets,
    get_bold_markup_text,
    get_markup_text_with_extra,
    get_markup_text_with_num_titles,
    hyphenate_text,
)
from barks_reader.core.reader_utils import read_title_list
from barks_reader.core.story_notes import story_note
from barks_reader.core.this_month import (
    MonthDate,
    get_month_group_heading,
    get_month_node_text,
    get_stories_in_month,
    get_submitted_on_this_day_text,
)

from .destinations import (
    AllSearchDestination,
    AllSeriesDestination,
    AppendixDestination,
    ArticleDestination,
    AtlasDestination,
    CategoriesDestination,
    CategoryDestination,
    CensorshipFixesDocDestination,
    CharactersDestination,
    ChooseForMeDestination,
    ChronologicalDestination,
    ContinueReadingDestination,
    CorpusStatsDestination,
    DocumentDestination,
    ExplorationsDestination,
    HistoryDestination,
    HowToDocDestination,
    IllustratedHistoryDestination,
    IndexDestination,
    IntroDestination,
    IntroDocDestination,
    IrregularPanelsDestination,
    LedgerDestination,
    LocationsIndexDestination,
    MainIndexDestination,
    NamesIndexDestination,
    OnlyUnreadDestination,
    PlaylistDestination,
    PlaylistsDestination,
    QuotesDestination,
    RandomTitlesDestination,
    ReadingDestination,
    SearchDestination,
    SeriesDestination,
    SignsDestination,
    SilhouettesDestination,
    SoundEffectsDestination,
    SpeechIndexDestination,
    SpeechWordsDestination,
    SplashesDestination,
    StatisticsDestination,
    StoriesDestination,
    TagDestination,
    TagGroupDestination,
    TagSearchDestination,
    TagYearRangeDestination,
    ThisMonthDestination,
    TitleSearchDestination,
    WhyUncensoredDocDestination,
    WikiIndexDestination,
    WordSearchDestination,
    YearRangeDestination,
    YearRangeKind,
)
from .view_states import ViewStates

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from datetime import date

    from barks_reader.core.reader_settings import ReaderSettings

    from .destinations import Destination


class NodeKind(Enum):
    """Which tree-view widget class the walker instantiates.

    `INTRO_TEXT` is a non-selectable prose row (a playlist's introduction); its
    already-hyphenated paragraph is carried in `NodeSpec.text`. `TICK_BOX` is a row
    with a box that a press ticks or clears; `NodeSpec.ticked` says which it starts as.
    """

    MAIN = auto()
    STORY_GROUP = auto()
    YEAR_RANGE = auto()
    TITLE_ROW = auto()
    INTRO_TEXT = auto()
    TICK_BOX = auto()


class PressAction(Enum):
    """Which press handler the walker binds to the node.

    `TOGGLE_ONLY` nodes keep the widget's default expand/collapse behavior.
    """

    TOGGLE_ONLY = auto()
    SET_VIEW_STATE = auto()
    OPEN_INTRO_DOC = auto()
    OPEN_HOW_TO_DOC = auto()
    OPEN_ARTICLE = auto()
    OPEN_WHY_UNCENSORED_DOC = auto()
    OPEN_CENSORSHIP_FIXES_DOC = auto()
    OPEN_WIKI_INDEX = auto()
    OPEN_CORPUS_STATS = auto()
    OPEN_DOCUMENT = auto()
    OPEN_ATLAS = auto()
    OPEN_LEDGER = auto()
    OPEN_QUOTES = auto()
    OPEN_SOUND_EFFECTS = auto()
    OPEN_CHARACTERS = auto()
    OPEN_SIGNS = auto()
    OPEN_SPLASHES = auto()
    OPEN_SILHOUETTES = auto()
    OPEN_IRREGULAR_PANELS = auto()
    TICK_ONLY_UNREAD = auto()


class NodeRegistration(Enum):
    """Which 'node created' hook the walker calls with the built widget."""

    SEARCH = auto()
    MAIN_INDEX = auto()
    SPEECH_INDEX = auto()
    NAMES_INDEX = auto()
    LOCATIONS_INDEX = auto()


@dataclass(frozen=True, slots=True)
class NodeSpec:
    """One navigable node: everything the walker needs to build its widget.

    `children` are built immediately; `lazy_children` is a zero-arg factory
    whose specs are built on the node's first expansion (title rows, and the
    hundreds of one-off characters, are deferred this way to keep the startup
    tree build fast). `lazy_tags` names the tags those specs will be of, so that
    one can be gone to before its row is made. With
    `repopulate_on_expand`, the factory is instead re-run on *every*
    expansion, replacing the previous children (the random-title nodes).
    """

    kind: NodeKind
    text: str = ""
    destination: Destination | None = None
    press_action: PressAction = PressAction.TOGGLE_ONLY
    register_as: NodeRegistration | None = None
    fanta_info: FantaComicBookInfo | None = None
    children: tuple[NodeSpec, ...] = field(default=())
    lazy_children: Callable[[], tuple[NodeSpec, ...]] | None = None
    lazy_tags: tuple[Tags, ...] = ()
    repopulate_on_expand: bool = False
    # A tick-box row's: asked when the row is made, for whether it starts ticked.
    ticked: Callable[[], bool] | None = None
    # A title row's note after its issue, "as Foxy Pete", "heard only", or "".
    note: str = ""


def build_reader_tree_spec(
    reader_settings: ReaderSettings,
    title_lists: dict[str, list[FantaComicBookInfo]],
    *,
    include_one_pagers_in_chrono: bool = False,
    read_states: Callable[[], ReadStates] | None = None,
    today: date | None = None,
) -> tuple[NodeSpec, ...]:
    """Compose the full reader navigation tree as `NodeSpec`s.

    Args:
        reader_settings: Source of the favourite-titles path, the wiki bundle dir and
            whether 'Choose for me' picks only from the stories not yet started.
        title_lists: Filtered title lists keyed as by `FilteredTitleLists`
            (series names, chrono years, and CS/US year keys).
        include_one_pagers_in_chrono: Whether `title_lists`' chrono year lists
            include one-pagers (checked against the expected title counts).
        read_states: Returns which stories are finished and which were left mid-way,
            asked each time 'Continue reading' or a 'Choose for me' node opens. Without it
            every story is unread.
        today: The date '<Month> in Barks' is named and filled for: today's, unless
            given. An app left running into the next month keeps the old one.

    Returns:
        The top-level specs in display order: Intro, The Stories, Search,
        Reading, Appendix, Index.

    """
    builder = _SpecBuilder(
        reader_settings,
        title_lists,
        include_one_pagers_in_chrono,
        read_states or ReadStates,
        today or datetime.now().astimezone().date(),
    )
    return (
        builder.intro_spec(),
        builder.stories_spec(),
        builder.search_spec(),
        builder.reading_spec(),
        builder.appendix_spec(),
        builder.index_spec(),
    )


def _title_rows(
    title_infos: Iterable[FantaComicBookInfo], tag: Tags | None = None
) -> tuple[NodeSpec, ...]:
    """Make a row per title; under a tag, a row notes its character's role, or heard only."""
    return tuple(
        NodeSpec(
            kind=NodeKind.TITLE_ROW,
            fanta_info=title_info,
            note="" if tag is None else story_note((tag,), title_info.comic_book_info.title),
        )
        for title_info in title_infos
    )


NUM_RANDOM_TITLES = 5

# A 'With <character>' node needs this many of the character's titles in the Fanta
# collection: five re-rolls of NUM_RANDOM_TITLES before a title must come round again.
# The spec builder asserts it (the Beagle Boys and Grandma Duck have 29).
MIN_CHARACTER_TITLES = NUM_RANDOM_TITLES * 5

# The 'With <character>' filter nodes under 'Choose for me': node text and the
# character's tag.
_CHARACTER_RANDOM_NODES: tuple[tuple[str, Tags], ...] = (
    (WITH_SCROOGE_NODE_TEXT, Tags.SCROOGE_NOT_IN_US),
    (WITH_GLADSTONE_NODE_TEXT, Tags.GLADSTONE_GANDER),
    (WITH_GYRO_NODE_TEXT, Tags.GYRO_GEARLOOSE),
    (WITH_DAISY_NODE_TEXT, Tags.DAISY),
    (WITH_BEAGLE_BOYS_NODE_TEXT, Tags.BEAGLE_BOYS),
    (WITH_GRANDMA_DUCK_NODE_TEXT, Tags.GRANDMA_DUCK),
)


def _random_title_rows(
    title_infos: list[FantaComicBookInfo],
    read_states: Callable[[], ReadStates],
    only_unread: Callable[[], bool],
) -> tuple[NodeSpec, ...]:
    """Make title rows for a fresh random sample, displayed chronologically.

    With `only_unread`, the sample is of the unread stories alone, however few are
    left, and a row saying so stands in when none is. A story left mid-way is not
    among them: 'Continue reading' has it.
    """
    if only_unread():
        states = read_states()
        title_infos = [
            info
            for info in title_infos
            if states.state_of(info.comic_book_info.get_title_str()) is ReadState.UNREAD
        ]
        if not title_infos:
            return (NodeSpec(kind=NodeKind.INTRO_TEXT, text=NOTHING_UNREAD_TEXT),)
    sample = random.sample(title_infos, min(len(title_infos), NUM_RANDOM_TITLES))
    sample.sort(key=lambda info: info.fanta_chronological_number)
    return _title_rows(sample)


def _continue_reading_rows(read_states: Callable[[], ReadStates]) -> tuple[NodeSpec, ...]:
    """Make title rows for the stories left mid-way, the most recently opened first."""
    title_infos = _fanta_infos(
        title
        for title_str in read_states().left_mid_way
        if (title := STR_TITLE_TO_ENUM.get(title_str)) is not None
    )
    if not title_infos:
        return (NodeSpec(kind=NodeKind.INTRO_TEXT, text=NOTHING_TO_CONTINUE_TEXT),)
    return _title_rows(title_infos)


def _month_rows(
    on_this_day: tuple[str, ...], title_infos: list[FantaComicBookInfo]
) -> tuple[NodeSpec, ...]:
    """Make a month group's children: a line for each story submitted today, then its titles."""
    on_this_day_rows = tuple(
        NodeSpec(kind=NodeKind.INTRO_TEXT, text=hyphenate_text(escape_editorial_brackets(text)))
        for text in on_this_day
    )
    return (*on_this_day_rows, *_title_rows(title_infos))


def _playlist_rows(intro_text: str, title_infos: list[FantaComicBookInfo]) -> tuple[NodeSpec, ...]:
    """Make a playlist's children: its intro paragraph, then its titles.

    The titles keep the curated order they were written in — unlike every other
    title list in the tree, they are deliberately not sorted.
    """
    intro_row = NodeSpec(kind=NodeKind.INTRO_TEXT, text=intro_text)
    return (intro_row, *_title_rows(title_infos))


def _year_range_node(
    year_range: tuple[int, int],
    year_range_titles: list[FantaComicBookInfo],
    *,
    extra_text: str,
    destination: YearRangeDestination | TagYearRangeDestination,
) -> NodeSpec:
    """Make a year-range group node, deferring its title rows until it opens."""
    return NodeSpec(
        kind=NodeKind.YEAR_RANGE,
        text=get_markup_text_with_extra(FilteredTitleLists.get_range_str(year_range), extra_text),
        destination=destination,
        lazy_children=partial(_title_rows, year_range_titles),
    )


def _fanta_infos(titles: Iterable[Titles]) -> list[FantaComicBookInfo]:
    """Return the titles' Fanta infos, in order, skipping titles outside the collection.

    Tag lists (and so tag categories) can hold titles outside the Fanta collection;
    every tree list of tagged titles is made through here, so they all skip the same
    titles and a tag's count agrees with its rows.
    """
    return [info for title in titles if (info := get_fanta_info(title)) is not None]


# Tags with titles enough to split into year groups in the tree, by submitted year as
# Chronological splits. Every tagged title must fall in one of its tag's ranges.
_SPLASH_YEAR_RANGES = ((1947, 1952), (1953, 1956), (1957, 1959), (1960, 1973))
TAG_YEAR_RANGES: dict[Tags, tuple[tuple[int, int], ...]] = {
    Tags.SPLASH_FULL: _SPLASH_YEAR_RANGES,
    Tags.SPLASH_CUT: _SPLASH_YEAR_RANGES,
    Tags.SPLASH_TITLE: _SPLASH_YEAR_RANGES,
}


def _tag_year_range_specs(tag: Tags, title_infos: list[FantaComicBookInfo]) -> tuple[NodeSpec, ...]:
    """Make a tag's year-range groups, each deferring its title rows."""
    specs: list[NodeSpec] = []
    grouped_count = 0
    for start, end in TAG_YEAR_RANGES[tag]:
        year_range_titles = [
            info for info in title_infos if start <= info.comic_book_info.submitted_year <= end
        ]
        grouped_count += len(year_range_titles)
        specs.append(
            _year_range_node(
                (start, end),
                year_range_titles,
                extra_text=_get_count_extra_text(year_range_titles),
                destination=TagYearRangeDestination(tag=tag, start=start, end=end),
            )
        )
    assert grouped_count == len(title_infos), (
        f'"{tag.value}" year-range groups hold {grouped_count} titles'
        f" but the tag has {len(title_infos)}"
    )
    return tuple(specs)


def _get_cs_year_range_extra_text(title_list: list[FantaComicBookInfo]) -> str:
    # Every Comics and Stories title ran in a numbered WDCS issue -- unlike the Uncle
    # Scrooge series there are no Dell Giants here, so this filter should never drop
    # anything. It is here so that a stray non-WDCS title cannot silently corrupt the
    # label; `test_comics_and_stories_series_is_all_wdcs` fails loudly if one appears.
    issue_numbers = [
        info.comic_book_info.issue_number
        for info in title_list
        if info.comic_book_info.issue_name is Issues.CS
    ]
    return _issue_span_text(Issues.CS, issue_numbers)


def _issue_span_text(issue: Issues, issue_numbers: list[int]) -> str:
    """Extra label text for a CS/US year range: the span of issues it covers, or none."""
    if not issue_numbers:
        return ""
    return f"{SHORT_ISSUE_NAME[issue]} {min(issue_numbers)}-{max(issue_numbers)}"


def _get_count_extra_text(title_list: list[FantaComicBookInfo]) -> str:
    """Extra label text for a year range labelled by its title count.

    The chronological, one-pager and cover ranges, and a tag's year groups.
    """
    return str(len(title_list))


# US 1-3 shipped as Four Color issues, so they carry an 'FC' issue name and an issue number
# in the hundreds. They are matched by that number rather than by their issue name.
_US_ISSUE_NUM_FOR_FC_ISSUE_NUM = {fc: us for us, fc in US_ISSUE_AS_FC_ISSUE.items()}


def _get_us_issue_number(fanta_info: FantaComicBookInfo) -> int | None:
    """Return the Uncle Scrooge issue number a title appeared in.

    Args:
        fanta_info: The title to look up.

    Returns:
        The Uncle Scrooge issue number, or ``None`` if the title did not run in one.

    """
    comic_book_info = fanta_info.comic_book_info
    if comic_book_info.issue_name is Issues.US:
        return comic_book_info.issue_number

    return _US_ISSUE_NUM_FOR_FC_ISSUE_NUM.get(comic_book_info.issue_number)


def _get_us_year_range_extra_text(title_list: list[FantaComicBookInfo]) -> str:
    # Some Uncle Scrooge Adventures ran in Dell Giants ('Uncle Scrooge Goes to Disneyland',
    # 'Disneyland Birthday Party') rather than in a numbered Uncle Scrooge. Those carry
    # their own issue #1, which would drag the lower bound of the range down to 1, so
    # only titles with a real Uncle Scrooge issue number count towards the label.
    issue_numbers = [
        issue_number
        for issue_number in (_get_us_issue_number(info) for info in title_list)
        if issue_number is not None
    ]
    return _issue_span_text(Issues.US, issue_numbers)


class _SpecBuilder:
    def __init__(
        self,
        reader_settings: ReaderSettings,
        title_lists: dict[str, list[FantaComicBookInfo]],
        include_one_pagers_in_chrono: bool,
        read_states: Callable[[], ReadStates] = ReadStates,
        today: date | None = None,
    ) -> None:
        self._read_states = read_states
        self._today = today or datetime.now().astimezone().date()
        self._reader_settings = reader_settings
        self._title_lists = title_lists
        self._include_one_pagers_in_chrono = include_one_pagers_in_chrono
        self._favourite_titles: list[Titles] | None = None  # read once, on first need

        self._series_names = [
            SERIES_CS,
            SERIES_DDA,
            SERIES_USA,
            SERIES_DDS,
            SERIES_USS,
            SERIES_GG,
            SERIES_MISC,
            SERIES_ONE_PAGERS,
            SERIES_COVERS,
        ]

    # --- Top-level nodes ---

    def intro_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=INTRO_NODE_TEXT,
            destination=IntroDestination(),
            children=(
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=INTRO_COMPLEAT_BARKS_READER_TEXT,
                    destination=IntroDocDestination(),
                    press_action=PressAction.OPEN_INTRO_DOC,
                ),
                # Second, after the welcome: where a new reader looks for instructions.
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=INTRO_HOW_TO_TEXT,
                    destination=HowToDocDestination(),
                    press_action=PressAction.OPEN_HOW_TO_DOC,
                ),
                self._article_spec(
                    ViewStates.ON_INTRO_DON_AULT_FANTA_INTRO_NODE,
                    Titles.DON_AULT___FANTAGRAPHICS_INTRODUCTION,
                ),
                *self._illustrated_history_specs(),
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=INTRO_BY_THE_NUMBERS_TEXT,
                    destination=CorpusStatsDestination(),
                    press_action=PressAction.OPEN_CORPUS_STATS,
                ),
            ),
        )

    def _illustrated_history_specs(self) -> tuple[NodeSpec, ...]:
        """Return the history's node with a child per chapter on disk; none without chapters."""
        root = self._reader_settings.sys_file_paths.get_illustrated_history_doc_dir()
        chapters = tuple(find_document_chapters(root))
        if not chapters:
            return ()
        view_state = ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE
        return (
            NodeSpec(
                kind=NodeKind.MAIN,
                text=INTRO_ILLUSTRATED_HISTORY_TEXT,
                destination=IllustratedHistoryDestination(),
                children=tuple(
                    NodeSpec(
                        kind=NodeKind.MAIN,
                        text=chapter.title,
                        destination=DocumentDestination(
                            view_state=view_state,
                            doc_dir=chapter.doc_dir,
                            title=chapter.title,
                            chapters=chapters,
                        ),
                        press_action=PressAction.OPEN_DOCUMENT,
                    )
                    for chapter in chapters
                ),
            ),
        )

    def stories_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=THE_STORIES_NODE_TEXT,
            destination=StoriesDestination(),
            children=(
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(CHRONOLOGICAL_NODE_TEXT),
                    destination=ChronologicalDestination(),
                    children=tuple(
                        self._chrono_year_range_spec(year_range)
                        for year_range in CHRONO_YEAR_RANGES
                    ),
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(SERIES_NODE_TEXT),
                    destination=AllSeriesDestination(),
                    children=tuple(
                        self._series_spec(series_name) for series_name in self._series_names
                    ),
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(CATEGORIES_NODE_TEXT),
                    destination=CategoriesDestination(),
                    children=tuple(self._category_spec(category) for category in TagCategories),
                ),
                self._explorations_spec(),
            ),
        )

    def _explorations_spec(self) -> NodeSpec:
        """Return the 'Explorations' node: the ways through the stories that are no list.

        Each row under it opens a screen of its own, as By the Numbers' does, that looks
        across every story at one thing: where they go, their money, their best lines, their noises.
        """
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_bold_markup_text(EXPLORATIONS_NODE_TEXT),
            destination=ExplorationsDestination(),
            children=(
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(ATLAS_NODE_TEXT),
                    destination=AtlasDestination(),
                    press_action=PressAction.OPEN_ATLAS,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(LEDGER_NODE_TEXT),
                    destination=LedgerDestination(),
                    press_action=PressAction.OPEN_LEDGER,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(QUOTES_NODE_TEXT),
                    destination=QuotesDestination(),
                    press_action=PressAction.OPEN_QUOTES,
                ),
                *self._wall_specs(),
            ),
        )

    def _wall_specs(self) -> tuple[NodeSpec, ...]:
        """Return the nodes of the walls of pictures, each if its wall's file is there.

        A data pack from before a wall has no such file.
        """
        sys_paths = self._reader_settings.sys_file_paths
        walls = (
            (
                sys_paths.get_characters_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(CHARACTERS_NODE_TEXT),
                    destination=CharactersDestination(),
                    press_action=PressAction.OPEN_CHARACTERS,
                ),
            ),
            (
                sys_paths.get_sound_effects_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(SOUND_EFFECTS_NODE_TEXT),
                    destination=SoundEffectsDestination(),
                    press_action=PressAction.OPEN_SOUND_EFFECTS,
                ),
            ),
            (
                sys_paths.get_signs_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(SIGNS_NODE_TEXT),
                    destination=SignsDestination(),
                    press_action=PressAction.OPEN_SIGNS,
                ),
            ),
            (
                sys_paths.get_splashes_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(SPLASHES_NODE_TEXT),
                    destination=SplashesDestination(),
                    press_action=PressAction.OPEN_SPLASHES,
                ),
            ),
            (
                sys_paths.get_silhouettes_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(SILHOUETTES_NODE_TEXT),
                    destination=SilhouettesDestination(),
                    press_action=PressAction.OPEN_SILHOUETTES,
                ),
            ),
            (
                sys_paths.get_irregular_panels_file(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=get_bold_markup_text(IRREGULAR_PANELS_NODE_TEXT),
                    destination=IrregularPanelsDestination(),
                    press_action=PressAction.OPEN_IRREGULAR_PANELS,
                ),
            ),
        )
        return tuple(spec for file, spec in walls if file.is_file())

    def search_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=SEARCH_NODE_TEXT,
            destination=SearchDestination(),
            register_as=NodeRegistration.SEARCH,
            children=(
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=ALL_SEARCH_NODE_TEXT,
                    destination=AllSearchDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=TITLE_SEARCH_NODE_TEXT,
                    destination=TitleSearchDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=TAG_SEARCH_NODE_TEXT,
                    destination=TagSearchDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=WORD_SEARCH_NODE_TEXT,
                    destination=WordSearchDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
            ),
        )

    def reading_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=READING_NODE_TEXT,
            destination=ReadingDestination(),
            children=(
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=CONTINUE_READING_NODE_TEXT,
                    destination=ContinueReadingDestination(),
                    lazy_children=partial(_continue_reading_rows, self._read_states),
                    repopulate_on_expand=True,
                ),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=CHOOSE_FOR_ME_NODE_TEXT,
                    destination=ChooseForMeDestination(),
                    children=(
                        NodeSpec(
                            kind=NodeKind.TICK_BOX,
                            text=ONLY_NOT_YET_READ_NODE_TEXT,
                            destination=OnlyUnreadDestination(),
                            press_action=PressAction.TICK_ONLY_UNREAD,
                            ticked=self._only_unread,
                        ),
                        self._random_titles_spec(SURPRISE_ME_NODE_TEXT, None),
                        self._random_titles_spec(
                            FROM_THE_1940S_NODE_TEXT, RANDOM_TITLE_YEAR_RANGES[0]
                        ),
                        self._random_titles_spec(
                            FROM_THE_1950S_NODE_TEXT, RANDOM_TITLE_YEAR_RANGES[1]
                        ),
                        self._random_titles_spec(
                            FROM_THE_1960S_NODE_TEXT, RANDOM_TITLE_YEAR_RANGES[2]
                        ),
                        self._category_random_titles_spec(
                            FROM_FAVOURITES_NODE_TEXT, TagCategories.FAVOURITES
                        ),
                        *(
                            self._character_random_titles_spec(text, tag)
                            for text, tag in _CHARACTER_RANDOM_NODES
                        ),
                    ),
                ),
                self._this_month_spec(),
                self._playlists_spec(),
                NodeSpec(
                    kind=NodeKind.STORY_GROUP,
                    text=HISTORY_NODE_TEXT,
                    destination=HistoryDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
            ),
        )

    def _this_month_spec(self) -> NodeSpec:
        month = self._today.month
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_month_node_text(month),
            destination=ThisMonthDestination(month=month),
            children=tuple(self._month_group_spec(dated_by) for dated_by in MonthDate),
        )

    def _month_group_spec(self, dated_by: MonthDate) -> NodeSpec:
        month = self._today.month
        stories = [
            info
            for info in get_stories_in_month(dated_by, month)
            if get_fanta_info(info.title) is not None
        ]
        # Only a submission date has a day, so only that group can say "today".
        on_this_day = (
            [
                text
                for info in stories
                if (text := get_submitted_on_this_day_text(info, self._today))
            ]
            if dated_by is MonthDate.SUBMITTED
            else []
        )
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_markup_text_with_num_titles(
                get_month_group_heading(dated_by, month), len(stories)
            ),
            destination=ThisMonthDestination(month=month, dated_by=dated_by),
            lazy_children=partial(
                _month_rows, tuple(on_this_day), _fanta_infos(info.title for info in stories)
            ),
        )

    def _playlists_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=PLAYLISTS_NODE_TEXT,
            destination=PlaylistsDestination(),
            children=tuple(self._playlist_spec(playlist) for playlist in PLAYLISTS),
        )

    @staticmethod
    def _playlist_spec(playlist: Playlist) -> NodeSpec:
        # Resolve the titles and hyphenate the intro here rather than inside the
        # lazy factory, so a curated title that is not in the Fanta collection
        # fails at startup rather than on the node's first expansion.
        title_infos = get_playlist_title_infos(playlist)
        intro_text = hyphenate_text(escape_editorial_brackets(playlist.intro))
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_markup_text_with_num_titles(playlist.heading, len(title_infos)),
            destination=PlaylistDestination(playlist_id=playlist.playlist_id),
            lazy_children=partial(_playlist_rows, intro_text, title_infos),
        )

    def _random_titles_spec(self, text: str, year_range: tuple[int, int] | None) -> NodeSpec:
        all_years = (CHRONO_YEAR_RANGES[0][0], CHRONO_YEAR_RANGES[-1][1])
        title_list = self._year_range_titles(year_range or all_years, str)
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=RandomTitlesDestination(year_range=year_range),
            lazy_children=self._random_rows_of(title_list),
            repopulate_on_expand=True,
        )

    def _only_unread(self) -> bool:
        """Whether the tick that heads 'Choose for me' is on, asked at each sample."""
        return self._reader_settings.choose_only_unread

    def _random_rows_of(
        self, title_list: list[FantaComicBookInfo]
    ) -> Callable[[], tuple[NodeSpec, ...]]:
        return partial(_random_title_rows, title_list, self._read_states, self._only_unread)

    def _character_random_titles_spec(self, text: str, tag: Tags) -> NodeSpec:
        title_list = _fanta_infos(get_sorted_tagged_titles(tag))
        assert len(title_list) >= MIN_CHARACTER_TITLES, (
            f'"{tag.value}" has too few titles for a random node:'
            f" {len(title_list)} < {MIN_CHARACTER_TITLES}"
        )
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=RandomTitlesDestination(tag=tag),
            lazy_children=self._random_rows_of(title_list),
            repopulate_on_expand=True,
        )

    def _category_random_titles_spec(self, text: str, category: TagCategories) -> NodeSpec:
        # A category aggregates every tag/group it contains (e.g. FAVOURITES spans
        # Barks', EveryGeek, personal, and Peter Schilling picks). The category's title
        # list is built at import, when the personal picks are still unread: reading
        # them puts them in it.
        if Tags.PERSONAL_FAVOURITES in get_all_tags_in_tag_category(category):
            self._get_favourite_titles()
        title_list = _fanta_infos(BARKS_TAG_CATEGORIES_TITLES[category])
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=RandomTitlesDestination(category=category),
            lazy_children=self._random_rows_of(title_list),
            repopulate_on_expand=True,
        )

    def appendix_spec(self) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=APPENDIX_NODE_TEXT,
            destination=AppendixDestination(),
            children=(
                self._article_spec(
                    ViewStates.ON_APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_NODE,
                    Titles.RICH_TOMMASO___ON_COLORING_BARKS,
                ),
                self._article_spec(
                    ViewStates.ON_APPENDIX_DON_AULT_LIFE_AMONG_DUCKS_NODE,
                    Titles.DON_AULT___LIFE_AMONG_THE_DUCKS,
                ),
                self._article_spec(
                    ViewStates.ON_APPENDIX_MAGGIE_THOMPSON_COMICS_READERS_FIND_COMIC_BOOK_GOLD_NODE,
                    Titles.MAGGIE_THOMPSON___COMICS_READERS_FIND_COMIC_BOOK_GOLD,
                ),
                self._article_spec(
                    ViewStates.ON_APPENDIX_GEORGE_LUCAS_AN_APPRECIATION_NODE,
                    Titles.GEORGE_LUCAS___AN_APPRECIATION,
                ),
                *self._why_uncensored_specs(),
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=APPENDIX_CENSORSHIP_FIXES_NODE_TEXT,
                    destination=CensorshipFixesDocDestination(),
                    press_action=PressAction.OPEN_CENSORSHIP_FIXES_DOC,
                ),
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=APPENDIX_STATISTICS_NODE_TEXT,
                    destination=StatisticsDestination(),
                    press_action=PressAction.SET_VIEW_STATE,
                ),
            ),
        )

    def _why_uncensored_specs(self) -> tuple[NodeSpec, ...]:
        """Return the essay's node; none on Reader Files that have not got its pages."""
        doc_dir = self._reader_settings.sys_file_paths.get_why_uncensored_doc_dir()
        if not doc_dir.is_dir() or not has_page_images(doc_dir):
            return ()
        return (
            NodeSpec(
                kind=NodeKind.MAIN,
                text=APPENDIX_WHY_UNCENSORED_NODE_TEXT,
                destination=WhyUncensoredDocDestination(),
                press_action=PressAction.OPEN_WHY_UNCENSORED_DOC,
            ),
        )

    def index_spec(self) -> NodeSpec:
        children = [
            NodeSpec(
                kind=NodeKind.MAIN,
                text=INDEX_MAIN_TEXT,
                destination=MainIndexDestination(),
                press_action=PressAction.SET_VIEW_STATE,
                register_as=NodeRegistration.MAIN_INDEX,
            ),
            NodeSpec(
                kind=NodeKind.MAIN,
                text=INDEX_SPEECH_TEXT,
                destination=SpeechIndexDestination(),
                register_as=NodeRegistration.SPEECH_INDEX,
                children=(
                    NodeSpec(
                        kind=NodeKind.MAIN,
                        text=INDEX_SPEECH_WORDS_TEXT,
                        destination=SpeechWordsDestination(),
                        press_action=PressAction.SET_VIEW_STATE,
                    ),
                    NodeSpec(
                        kind=NodeKind.MAIN,
                        text=INDEX_NAMES_TEXT,
                        destination=NamesIndexDestination(),
                        press_action=PressAction.SET_VIEW_STATE,
                        register_as=NodeRegistration.NAMES_INDEX,
                    ),
                    NodeSpec(
                        kind=NodeKind.MAIN,
                        text=INDEX_LOCATIONS_TEXT,
                        destination=LocationsIndexDestination(),
                        press_action=PressAction.SET_VIEW_STATE,
                        register_as=NodeRegistration.LOCATIONS_INDEX,
                    ),
                ),
            ),
        ]

        # Optional entry: shown only when the wiki-bundle setting resolves to a
        # real OKF bundle. Pressing it switches to the wiki reader screen. A
        # saved-node restore shows the destination's view, as it does for every
        # node: it never replays the press, so the wiki does not open at start-up.
        if self._reader_settings.wiki_bundle_dir is not None:
            children.append(
                NodeSpec(
                    kind=NodeKind.MAIN,
                    text=INDEX_WIKI_TEXT,
                    destination=WikiIndexDestination(),
                    press_action=PressAction.OPEN_WIKI_INDEX,
                )
            )

        return NodeSpec(
            kind=NodeKind.MAIN,
            text=INDEX_NODE_TEXT,
            destination=IndexDestination(),
            children=tuple(children),
        )

    # --- Story subtree helpers ---

    def _chrono_year_range_spec(self, year_range: tuple[int, int]) -> NodeSpec:
        year_range_titles = self._year_range_titles(year_range, str)
        assert len(year_range_titles) == get_num_comic_book_titles(
            year_range, include_one_pagers=self._include_one_pagers_in_chrono
        )

        return self._year_range_spec(
            year_range,
            year_range_titles,
            extra_text=_get_count_extra_text(year_range_titles),
            kind=YearRangeKind.CHRONO,
        )

    def _series_spec(self, series_name: str) -> NodeSpec:
        title_list = self._title_lists[series_name]
        text = get_markup_text_with_num_titles(series_name, len(title_list))
        destination = SeriesDestination(series_name=series_name)

        if series_name == SERIES_CS:
            return NodeSpec(
                kind=NodeKind.STORY_GROUP,
                text=text,
                destination=destination,
                children=tuple(
                    self._series_year_range_spec(
                        year_range,
                        kind=YearRangeKind.CS,
                        year_key_func=FilteredTitleLists.get_cs_year_key_from_year,
                        extra_text_func=_get_cs_year_range_extra_text,
                    )
                    for year_range in CS_YEAR_RANGES
                ),
            )

        if series_name == SERIES_USA:
            return NodeSpec(
                kind=NodeKind.STORY_GROUP,
                text=text,
                destination=destination,
                children=tuple(
                    self._series_year_range_spec(
                        year_range,
                        kind=YearRangeKind.US,
                        year_key_func=FilteredTitleLists.get_us_year_key_from_year,
                        extra_text_func=_get_us_year_range_extra_text,
                    )
                    for year_range in US_YEAR_RANGES
                ),
            )

        if series_name == SERIES_ONE_PAGERS:
            return self._year_range_series_spec(
                text,
                destination,
                title_list,
                year_ranges=ONE_PAGER_YEAR_RANGES,
                kind=YearRangeKind.ONE_PAGER,
                year_key_func=FilteredTitleLists.get_one_pager_year_key_from_year,
            )

        if series_name == SERIES_COVERS:
            return self._year_range_series_spec(
                text,
                destination,
                title_list,
                year_ranges=COVER_YEAR_RANGES,
                kind=YearRangeKind.COVER,
                year_key_func=FilteredTitleLists.get_cover_year_key_from_year,
            )

        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=destination,
            lazy_children=partial(_title_rows, title_list),
        )

    def _year_range_series_spec(
        self,
        text: str,
        destination: SeriesDestination,
        title_list: list[FantaComicBookInfo],
        *,
        year_ranges: list[tuple[int, int]],
        kind: YearRangeKind,
        year_key_func: Callable[[int], str],
    ) -> NodeSpec:
        """Build a series node split into year-range groups (One Pagers / Covers).

        Unlike CS/US, these groups reuse their parent series' background and label
        themselves with a plain title count. The assert guards against a title
        falling outside every range (e.g. an undated cover) and silently vanishing.
        """
        children: list[NodeSpec] = []
        grouped_count = 0
        for year_range in year_ranges:
            year_range_titles = self._year_range_titles(year_range, year_key_func)
            grouped_count += len(year_range_titles)
            children.append(
                self._year_range_spec(
                    year_range,
                    year_range_titles,
                    extra_text=_get_count_extra_text(year_range_titles),
                    kind=kind,
                )
            )
        assert grouped_count == len(title_list), (
            f"{kind} year-range groups hold {grouped_count} titles"
            f" but the series has {len(title_list)}"
        )
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=destination,
            children=tuple(children),
        )

    def _series_year_range_spec(
        self,
        year_range: tuple[int, int],
        *,
        kind: YearRangeKind,
        year_key_func: Callable[[int], str],
        extra_text_func: Callable[[list[FantaComicBookInfo]], str],
    ) -> NodeSpec:
        year_range_titles = self._year_range_titles(year_range, year_key_func)
        return self._year_range_spec(
            year_range,
            year_range_titles,
            extra_text=extra_text_func(year_range_titles),
            kind=kind,
        )

    def _year_range_spec(
        self,
        year_range: tuple[int, int],
        year_range_titles: list[FantaComicBookInfo],
        *,
        extra_text: str,
        kind: YearRangeKind,
    ) -> NodeSpec:
        return _year_range_node(
            year_range,
            year_range_titles,
            extra_text=extra_text,
            destination=YearRangeDestination(start=year_range[0], end=year_range[1], kind=kind),
        )

    def _year_range_titles(
        self, year_range: tuple[int, int], year_key_func: Callable[[int], str]
    ) -> list[FantaComicBookInfo]:
        year_range_titles: list[FantaComicBookInfo] = []
        for year in range(year_range[0], year_range[1] + 1):
            year_range_titles.extend(self._title_lists[year_key_func(year)])
        return year_range_titles

    # --- Category subtree helpers ---

    def _category_spec(self, category: TagCategories) -> NodeSpec:
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_bold_markup_text(category.value),
            destination=CategoryDestination(category=category.value),
            children=self._tag_or_group_specs(BARKS_TAG_CATEGORIES[category]),
        )

    def _tag_or_group_specs(
        self, tags_or_groups: Iterable[Tags | TagGroups]
    ) -> tuple[NodeSpec, ...]:
        specs = []
        for tag_or_group in tags_or_groups:
            if isinstance(tag_or_group, Tags):
                specs.append(self._tag_spec(tag_or_group))
            elif isinstance(tag_or_group, TagGroups):
                specs.append(self._tag_group_spec(tag_or_group))
            else:
                # Fail loudly on malformed tag data instead of silently
                # dropping the entry from the Categories subtree.
                assert_never(tag_or_group)
        return tuple(specs)

    def _tag_group_spec(self, tag_group: TagGroups) -> NodeSpec:
        members = BARKS_TAG_GROUPS[tag_group]
        text = get_bold_markup_text(tag_group.value)
        destination = TagGroupDestination(tag_group=tag_group)
        if tag_group in ONE_OFF_CHARACTER_LETTERS:
            # Two rows in five of the whole tree, were they made at startup.
            return NodeSpec(
                kind=NodeKind.STORY_GROUP,
                text=text,
                destination=destination,
                lazy_children=partial(self._tag_or_group_specs, members),
                lazy_tags=tuple(tag for tag in members if isinstance(tag, Tags)),
            )
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=text,
            destination=destination,
            children=self._tag_or_group_specs(members),
        )

    def _tag_spec(self, tag: Tags) -> NodeSpec:
        # The count in the label is of the rows: titles in the Fanta collection.
        title_infos = _fanta_infos(self._get_tagged_titles(tag))
        if tag in TAG_YEAR_RANGES:
            # The year groups are made now, so a title outside every range fails at
            # startup (as the series' year groups do) rather than on the node's first
            # expansion; each group's title rows are still deferred.
            return NodeSpec(
                kind=NodeKind.STORY_GROUP,
                text=get_markup_text_with_num_titles(tag.value, len(title_infos)),
                destination=TagDestination(tag=tag),
                children=_tag_year_range_specs(tag, title_infos),
            )
        return NodeSpec(
            kind=NodeKind.STORY_GROUP,
            text=get_markup_text_with_num_titles(tag.value, len(title_infos)),
            destination=TagDestination(tag=tag),
            lazy_children=partial(_title_rows, title_infos, tag),
        )

    def _get_tagged_titles(self, tag: Tags) -> list[Titles]:
        if tag != Tags.PERSONAL_FAVOURITES:
            return get_sorted_tagged_titles(tag)

        return self._get_favourite_titles()

    def _get_favourite_titles(self) -> list[Titles]:
        if self._favourite_titles is None:
            path = self._reader_settings.sys_file_paths.get_favourite_titles_path()
            self._favourite_titles = read_title_list(path)
            special_case_personal_favourites_tag_update(self._favourite_titles)
        return self._favourite_titles

    # --- Shared leaf helpers ---

    @staticmethod
    def _article_spec(view_state: ViewStates, article_title: Titles) -> NodeSpec:
        # Named from the one map the readers' bars name an open article from too.
        return NodeSpec(
            kind=NodeKind.MAIN,
            text=ARTICLE_TITLE_TEXTS[article_title],
            destination=ArticleDestination(view_state=view_state, article_title=article_title),
            press_action=PressAction.OPEN_ARTICLE,
        )
