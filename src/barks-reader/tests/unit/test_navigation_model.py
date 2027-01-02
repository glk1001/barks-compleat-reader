"""Unit tests for the Kivy-free NavigationModel.

These tests must import only from `barks_reader.core.navigation` and from
domain packages (`barks_fantagraphics`). Any import of Kivy, `barks_reader.ui`,
or a widget-level module would violate the core/ui boundary this refactor
is establishing.
"""

from __future__ import annotations

import importlib
import pkgutil
import sys
from pathlib import Path

import barks_reader.core.navigation
import pytest
from barks_fantagraphics.barks_tags import TagCategories, TagGroups, Tags
from barks_fantagraphics.barks_titles import Titles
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
)
from barks_reader.core.filtered_title_lists import FilteredTitleLists
from barks_reader.core.navigation import (
    AllSearchDestination,
    AppendixDestination,
    ArticleDestination,
    AtlasDestination,
    BottomScreen,
    CategoriesDestination,
    CategoryDestination,
    CensorshipFixesDocDestination,
    CharactersDestination,
    ChooseForMeDestination,
    ChronologicalDestination,
    ContinueReadingDestination,
    CorpusStatsDestination,
    Destination,
    DocumentDestination,
    ExplorationsDestination,
    HistoryDestination,
    HowToDocDestination,
    IndexDestination,
    IntroDestination,
    IntroDocDestination,
    IrregularPanelsDestination,
    LedgerDestination,
    LocationsIndexDestination,
    MainIndexDestination,
    NamesIndexDestination,
    NavigationModel,
    OnlyUnreadDestination,
    PlaylistDestination,
    PlaylistsDestination,
    QuotesDestination,
    RandomTitlesDestination,
    ReadingDestination,
    ReopenKind,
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
    TitleDestination,
    TitleSearchDestination,
    WhyUncensoredDocDestination,
    WikiIndexDestination,
    WordSearchDestination,
    YearRangeDestination,
    YearRangeKind,
)
from barks_reader.core.navigation.view_states import ViewStates
from barks_reader.core.search_focus import SearchScreenMode
from barks_reader.core.testing import fake_fanta_info
from barks_reader.core.this_month import MonthDate
from barks_reader.core.view_request import ViewRequest


@pytest.fixture
def model() -> NavigationModel:
    return NavigationModel()


# --- view_state_for: simple no-payload destinations -----------------------


@pytest.mark.parametrize(
    ("destination", "expected_state"),
    [
        (IntroDestination(), ViewStates.ON_INTRO_NODE),
        (IntroDocDestination(), ViewStates.ON_INTRO_COMPLEAT_BARKS_READER_NODE),
        (HowToDocDestination(), ViewStates.ON_INTRO_HOW_TO_NODE),
        (StoriesDestination(), ViewStates.ON_THE_STORIES_NODE),
        (ChronologicalDestination(), ViewStates.ON_CHRONO_BY_YEAR_NODE),
        (CategoriesDestination(), ViewStates.ON_CATEGORIES_NODE),
        (ExplorationsDestination(), ViewStates.ON_EXPLORATIONS_NODE),
        (AtlasDestination(), ViewStates.ON_ATLAS_NODE),
        (LedgerDestination(), ViewStates.ON_LEDGER_NODE),
        (QuotesDestination(), ViewStates.ON_QUOTES_NODE),
        (SoundEffectsDestination(), ViewStates.ON_SOUND_EFFECTS_NODE),
        (CharactersDestination(), ViewStates.ON_CHARACTERS_NODE),
        (SignsDestination(), ViewStates.ON_SIGNS_NODE),
        (SplashesDestination(), ViewStates.ON_SPLASHES_NODE),
        (SilhouettesDestination(), ViewStates.ON_SILHOUETTES_NODE),
        (IrregularPanelsDestination(), ViewStates.ON_IRREGULAR_PANELS_NODE),
        (SearchDestination(), ViewStates.ON_SEARCH_NODE),
        (AllSearchDestination(), ViewStates.ON_ALL_SEARCH_NODE),
        (TitleSearchDestination(), ViewStates.ON_TITLE_SEARCH_NODE),
        (TagSearchDestination(), ViewStates.ON_TAG_SEARCH_NODE),
        (WordSearchDestination(), ViewStates.ON_WORD_SEARCH_NODE),
        (ReadingDestination(), ViewStates.ON_READING_NODE),
        (HistoryDestination(), ViewStates.ON_HISTORY_NODE),
        (ContinueReadingDestination(), ViewStates.ON_READING_NODE),
        (ChooseForMeDestination(), ViewStates.ON_CHOOSE_FOR_ME_NODE),
        (OnlyUnreadDestination(), ViewStates.ON_CHOOSE_FOR_ME_NODE),
        (PlaylistsDestination(), ViewStates.ON_PLAYLISTS_NODE),
        (AppendixDestination(), ViewStates.ON_APPENDIX_NODE),
        (StatisticsDestination(), ViewStates.ON_APPENDIX_STATISTICS_NODE),
        (WhyUncensoredDocDestination(), ViewStates.ON_APPENDIX_WHY_UNCENSORED_NODE),
        (CensorshipFixesDocDestination(), ViewStates.ON_APPENDIX_CENSORSHIP_FIXES_NODE),
        (IndexDestination(), ViewStates.ON_INDEX_NODE),
        (MainIndexDestination(), ViewStates.ON_INDEX_MAIN_NODE),
        (SpeechIndexDestination(), ViewStates.ON_INDEX_SPEECH_NODE),
        (SpeechWordsDestination(), ViewStates.ON_INDEX_SPEECH_WORDS_NODE),
        (NamesIndexDestination(), ViewStates.ON_INDEX_NAMES_NODE),
        (LocationsIndexDestination(), ViewStates.ON_INDEX_LOCATIONS_NODE),
    ],
)
def test_view_state_for_simple_destination(
    model: NavigationModel, destination: Destination, expected_state: ViewStates
) -> None:
    request = model.view_state_for(destination)
    assert request.view_state is expected_state
    assert request == ViewRequest(view_state=expected_state)


def test_view_state_for_title_destination(model: NavigationModel) -> None:
    request = model.view_state_for(TitleDestination(fanta_info=fake_fanta_info()))
    assert request.view_state is ViewStates.ON_TITLE_NODE
    assert request == ViewRequest(view_state=ViewStates.ON_TITLE_NODE)


@pytest.mark.parametrize(
    ("year_range", "expected_range_str"),
    [
        (None, ""),
        ((1942, 1949), "1942-1949"),
        ((1950, 1959), "1950-1959"),
        ((1960, 1971), "1960-1971"),
    ],
)
def test_view_state_for_random_titles_destination(
    model: NavigationModel, year_range: tuple[int, int] | None, expected_range_str: str
) -> None:
    request = model.view_state_for(RandomTitlesDestination(year_range=year_range))
    assert request.view_state is ViewStates.ON_RANDOM_TITLES_NODE
    assert request.year_range == expected_range_str
    assert request.tag is None
    assert request.category == ""


def test_view_state_for_character_random_titles_destination(model: NavigationModel) -> None:
    request = model.view_state_for(RandomTitlesDestination(tag=Tags.SCROOGE_NOT_IN_US))
    assert request.view_state is ViewStates.ON_RANDOM_TITLES_NODE
    assert request.year_range == ""
    assert request.tag is Tags.SCROOGE_NOT_IN_US


def test_view_state_for_category_random_titles_destination(model: NavigationModel) -> None:
    request = model.view_state_for(RandomTitlesDestination(category=TagCategories.FAVOURITES))
    assert request.view_state is ViewStates.ON_RANDOM_TITLES_NODE
    assert request.year_range == ""
    assert request.tag is None
    assert request.category == TagCategories.FAVOURITES.value


def test_view_state_for_playlist_destination(model: NavigationModel) -> None:
    request = model.view_state_for(PlaylistDestination(playlist_id="bravery"))
    assert request.view_state is ViewStates.ON_PLAYLIST_NODE
    assert request.playlist_id == "bravery"


@pytest.mark.parametrize("dated_by", [None, *MonthDate])
def test_view_state_for_a_month_node_and_its_groups(
    model: NavigationModel, dated_by: MonthDate | None
) -> None:
    request = model.view_state_for(ThisMonthDestination(month=11, dated_by=dated_by))
    assert request.view_state is ViewStates.ON_THIS_MONTH_NODE
    assert request.month == 11  # noqa: PLR2004


@pytest.mark.parametrize(
    ("parent", "expected"),
    [
        (RandomTitlesDestination(), True),
        (OnlyUnreadDestination(), False),
        (ContinueReadingDestination(), False),
        (PlaylistDestination(playlist_id="bravery"), True),
        (PlaylistsDestination(), False),
        (RandomTitlesDestination(year_range=(1950, 1959)), True),
        (RandomTitlesDestination(tag=Tags.SCROOGE_NOT_IN_US), True),
        (RandomTitlesDestination(category=TagCategories.FAVOURITES), True),
        (TagDestination(tag=Tags.SCROOGE_NOT_IN_US), False),
        (SeriesDestination(series_name=SERIES_CS), False),
        (None, False),
    ],
)
def test_keep_top_view_for_title_under(
    model: NavigationModel, parent: Destination | None, expected: bool
) -> None:
    assert model.keep_top_view_for_title_under(parent) is expected


# --- view_state_for: series --------------------------------------------


@pytest.mark.parametrize(
    ("series_name", "expected_state"),
    [
        (SERIES_CS, ViewStates.ON_CS_NODE),
        (SERIES_DDA, ViewStates.ON_DD_NODE),
        (SERIES_USA, ViewStates.ON_US_NODE),
        (SERIES_DDS, ViewStates.ON_DDS_NODE),
        (SERIES_USS, ViewStates.ON_USS_NODE),
        (SERIES_GG, ViewStates.ON_GG_NODE),
        (SERIES_MISC, ViewStates.ON_MISC_NODE),
        (SERIES_ONE_PAGERS, ViewStates.ON_ONE_PAGERS_NODE),
        (SERIES_COVERS, ViewStates.ON_COVERS_NODE),
    ],
)
def test_view_state_for_series(
    model: NavigationModel, series_name: str, expected_state: ViewStates
) -> None:
    request = model.view_state_for(SeriesDestination(series_name=series_name))
    assert request.view_state is expected_state
    assert request == ViewRequest(view_state=expected_state)


# --- view_state_for: year ranges --------------------------------------


@pytest.mark.parametrize(
    ("kind", "expected_state", "expected_param"),
    [
        (YearRangeKind.CHRONO, ViewStates.ON_YEAR_RANGE_NODE, "year_range"),
        (YearRangeKind.CS, ViewStates.ON_CS_YEAR_RANGE_NODE, "cs_year_range"),
        (YearRangeKind.US, ViewStates.ON_US_YEAR_RANGE_NODE, "us_year_range"),
    ],
)
def test_view_state_for_year_range(
    model: NavigationModel,
    kind: YearRangeKind,
    expected_state: ViewStates,
    expected_param: str,
) -> None:
    dest = YearRangeDestination(start=1942, end=1946, kind=kind)
    request = model.view_state_for(dest)
    assert request.view_state is expected_state
    assert getattr(request, expected_param) == FilteredTitleLists.get_range_str((1942, 1946))


@pytest.mark.parametrize(
    ("kind", "expected_state"),
    [
        (YearRangeKind.ONE_PAGER, ViewStates.ON_ONE_PAGERS_NODE),
        (YearRangeKind.COVER, ViewStates.ON_COVERS_NODE),
    ],
)
def test_view_state_for_one_pager_and_cover_year_range_reuses_series_state(
    model: NavigationModel,
    kind: YearRangeKind,
    expected_state: ViewStates,
) -> None:
    """One-pager/cover year groups reuse the parent series view state (no range param)."""
    dest = YearRangeDestination(start=1946, end=1952, kind=kind)
    request = model.view_state_for(dest)
    assert request.view_state is expected_state
    assert request.year_range == ""
    assert request.cs_year_range == ""
    assert request.us_year_range == ""


# --- view_state_for: category / tag_group / tag -----------------------


def test_view_state_for_category(model: NavigationModel) -> None:
    request = model.view_state_for(CategoryDestination(category="My Category"))
    assert request.view_state is ViewStates.ON_CATEGORY_NODE
    assert request.category == "My Category"


def test_view_state_for_tag_group(model: NavigationModel) -> None:
    request = model.view_state_for(TagGroupDestination(tag_group=TagGroups.AFRICA))
    assert request.view_state is ViewStates.ON_TAG_GROUP_NODE
    assert request.tag_group == TagGroups.AFRICA


def test_view_state_for_tag(model: NavigationModel) -> None:
    request = model.view_state_for(TagDestination(tag=Tags.AIRPLANES))
    assert request.view_state is ViewStates.ON_TAG_NODE
    assert request.tag == Tags.AIRPLANES


def test_view_state_for_a_tags_year_group_is_the_tags(model: NavigationModel) -> None:
    request = model.view_state_for(
        TagYearRangeDestination(tag=Tags.SPLASH_FULL, start=1953, end=1956)
    )
    assert request.view_state is ViewStates.ON_TAG_NODE
    assert request.tag == Tags.SPLASH_FULL


# --- view_state_for: article ----------------------------------------


def test_view_state_for_article_returns_carried_state(model: NavigationModel) -> None:
    dest = ArticleDestination(
        view_state=ViewStates.ON_APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_NODE,
        article_title=Titles.RICH_TOMMASO___ON_COLORING_BARKS,
    )
    request = model.view_state_for(dest)
    assert request.view_state is ViewStates.ON_APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_NODE
    assert request == ViewRequest(
        view_state=ViewStates.ON_APPENDIX_RICH_TOMMASO_ON_COLORING_BARKS_NODE
    )


# --- view_state_for: unknown destination ------------------------------


def test_view_state_for_unknown_destination_raises(model: NavigationModel) -> None:
    class UnregisteredDestination(Destination):
        pass

    # The offending destination class is named, so the message points at what to
    # register rather than just saying something is missing.
    with pytest.raises(
        RuntimeError, match=r"^No view state mapping for destination: UnregisteredDestination$"
    ):
        model.view_state_for(UnregisteredDestination())


def test_a_tag_kind_year_range_destination_is_a_mistake(model: NavigationModel) -> None:
    """A tag's year group is a TagYearRangeDestination; the kind is only a width hint."""
    with pytest.raises(RuntimeError, match="tag year range is not a YearRangeDestination"):
        model.view_state_for(YearRangeDestination(start=1947, end=1952, kind=YearRangeKind.TAG))


# --- child_to_open_on ---------------------------------------------------


def test_search_opens_on_all_before_any_search_is_used(model: NavigationModel) -> None:
    assert model.child_to_open_on(SearchDestination()) is AllSearchDestination


@pytest.mark.parametrize(
    "last_search",
    [AllSearchDestination, TitleSearchDestination, TagSearchDestination, WordSearchDestination],
)
def test_search_opens_on_the_search_last_used(
    model: NavigationModel, last_search: type[Destination]
) -> None:
    assert model.child_to_open_on(SearchDestination(), last_search) is last_search


def test_a_last_search_that_is_no_search_opens_search_on_all(model: NavigationModel) -> None:
    assert model.child_to_open_on(SearchDestination(), ReadingDestination) is AllSearchDestination


def test_the_last_search_does_not_reach_other_nodes(model: NavigationModel) -> None:
    assert model.child_to_open_on(SpeechIndexDestination(), WordSearchDestination) is (
        SpeechWordsDestination
    )
    assert model.child_to_open_on(ReadingDestination(), WordSearchDestination) is None


@pytest.mark.parametrize(
    ("dest", "kind"),
    [
        (AllSearchDestination(), AllSearchDestination),
        (TitleSearchDestination(), TitleSearchDestination),
        (TagSearchDestination(), TagSearchDestination),
        (WordSearchDestination(), WordSearchDestination),
        (SearchDestination(), None),
        (ReadingDestination(), None),
        (None, None),
    ],
)
def test_search_kind_of(
    model: NavigationModel, dest: Destination | None, kind: type[Destination] | None
) -> None:
    assert model.search_kind_of(dest) is kind


@pytest.mark.parametrize(
    ("mode", "kind"),
    [
        (SearchScreenMode.ALL, AllSearchDestination),
        (SearchScreenMode.TITLE, TitleSearchDestination),
        (SearchScreenMode.TAG, TagSearchDestination),
        (SearchScreenMode.WORD, WordSearchDestination),
    ],
)
def test_each_search_mode_has_its_node_under_search(
    model: NavigationModel, mode: SearchScreenMode, kind: type[Destination]
) -> None:
    assert model.search_kind_for_mode(mode) is kind


def test_every_search_mode_has_a_node() -> None:
    assert {NavigationModel.search_kind_for_mode(mode) for mode in SearchScreenMode} == {
        AllSearchDestination,
        TitleSearchDestination,
        TagSearchDestination,
        WordSearchDestination,
    }


def test_the_speech_index_opens_on_its_words(model: NavigationModel) -> None:
    assert model.child_to_open_on(SpeechIndexDestination()) is SpeechWordsDestination


@pytest.mark.parametrize(
    "parent",
    [
        AllSearchDestination(),
        TitleSearchDestination(),
        TagSearchDestination(),
        WordSearchDestination(),
        SpeechWordsDestination(),
        ReadingDestination(),
        IntroDestination(),
    ],
)
def test_other_nodes_open_on_themselves(model: NavigationModel, parent: Destination) -> None:
    assert model.child_to_open_on(parent) is None


# --- auto_select_target -----------------------------------------------


def test_auto_select_target_returns_single_title_child(model: NavigationModel) -> None:
    only_child = TitleDestination(fanta_info=fake_fanta_info())
    parent = TagDestination(tag=Tags.AIRPLANES)

    result = model.auto_select_target(parent, [only_child])
    assert result is only_child


def test_auto_select_target_none_when_no_title_children(model: NavigationModel) -> None:
    parent = TagGroupDestination(tag_group=TagGroups.AFRICA)
    children = [TagDestination(tag=Tags.AIRPLANES), TagDestination(tag=Tags.ALASKA)]

    assert model.auto_select_target(parent, children) is None


def test_auto_select_target_none_when_multiple_title_children(model: NavigationModel) -> None:
    parent = TagDestination(tag=Tags.AIRPLANES)
    children = [
        TitleDestination(fanta_info=fake_fanta_info()),
        TitleDestination(fanta_info=fake_fanta_info()),
    ]

    assert model.auto_select_target(parent, children) is None


def test_auto_select_target_ignores_non_title_siblings(model: NavigationModel) -> None:
    """One title + one non-title sibling still counts as a single-title-child parent."""
    title = TitleDestination(fanta_info=fake_fanta_info())
    other = TagDestination(tag=Tags.AIRPLANES)
    parent = CategoryDestination(category="X")

    assert model.auto_select_target(parent, [other, title]) is title


# --- tag_context ------------------------------------------------------


def test_tag_context_extracts_tag(model: NavigationModel) -> None:
    assert model.tag_context(TagDestination(tag=Tags.AIRPLANES)) is Tags.AIRPLANES


def test_tag_context_extracts_the_tag_of_its_year_group(model: NavigationModel) -> None:
    destination = TagYearRangeDestination(tag=Tags.SPLASH_FULL, start=1947, end=1952)
    assert model.tag_context(destination) is Tags.SPLASH_FULL


def test_tag_context_extracts_tag_group(model: NavigationModel) -> None:
    assert model.tag_context(TagGroupDestination(tag_group=TagGroups.AFRICA)) is TagGroups.AFRICA


def test_tag_context_extracts_the_tag_of_a_with_character_node(model: NavigationModel) -> None:
    """A 'With the Beagle Boys' title has the tag's pages to offer, as under the tag itself."""
    assert model.tag_context(RandomTitlesDestination(tag=Tags.BEAGLE_BOYS)) is Tags.BEAGLE_BOYS


def test_the_other_choose_for_me_nodes_are_no_tag_context(model: NavigationModel) -> None:
    assert model.tag_context(RandomTitlesDestination(year_range=(1950, 1959))) is None
    assert model.tag_context(RandomTitlesDestination(category=TagCategories.CHARACTERS)) is None


@pytest.mark.parametrize(
    "destination",
    [
        IntroDestination(),
        TitleDestination(fanta_info=fake_fanta_info()),
        CategoryDestination(category="X"),
        YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CHRONO),
    ],
)
def test_tag_context_returns_none_for_non_tag_destinations(
    model: NavigationModel, destination: Destination
) -> None:
    assert model.tag_context(destination) is None


# --- what a node is, from its destination ------------------------------

_A_CHAPTER = DocumentDestination(
    view_state=ViewStates.ON_INTRO_ILLUSTRATED_HISTORY_NODE,
    doc_dir=Path("history/chapter-1"),
    title="Chapter 1",
)

# One of each kind the three questions below are asked of and say no to.
_OTHER_DESTINATIONS = [
    None,
    IntroDestination(),
    HowToDocDestination(),
    SearchDestination(),
    TitleSearchDestination(),
    IndexDestination(),
    AppendixDestination(),
    ReadingDestination(),
    TagDestination(tag=Tags.AIRPLANES),
    YearRangeDestination(start=1942, end=1946, kind=YearRangeKind.CHRONO),
]


def test_a_title_destination_is_a_title(model: NavigationModel) -> None:
    assert model.is_title(TitleDestination(fanta_info=fake_fanta_info()))


@pytest.mark.parametrize(
    "destination",
    [
        *_OTHER_DESTINATIONS,
        MainIndexDestination(),
        HistoryDestination(),
        WikiIndexDestination(),
        _A_CHAPTER,
        ArticleDestination(article_title=Titles.VOODOO_HOODOO, view_state=ViewStates.ON_INTRO_NODE),
    ],
)
def test_nothing_else_is_a_title(model: NavigationModel, destination: Destination | None) -> None:
    assert not model.is_title(destination)


@pytest.mark.parametrize(
    ("destination", "screen"),
    [
        (MainIndexDestination(), BottomScreen.MAIN_INDEX),
        (SpeechIndexDestination(), BottomScreen.SPEECH_INDEX),
        # Words shows the speech index's own screen.
        (SpeechWordsDestination(), BottomScreen.SPEECH_INDEX),
        (NamesIndexDestination(), BottomScreen.NAMES_INDEX),
        (LocationsIndexDestination(), BottomScreen.LOCATIONS_INDEX),
        (StatisticsDestination(), BottomScreen.STATISTICS),
        (HistoryDestination(), BottomScreen.HISTORY),
    ],
)
def test_enter_moves_the_keys_into_the_nodes_bottom_screen(
    model: NavigationModel, destination: Destination, screen: BottomScreen
) -> None:
    assert model.bottom_screen_on_enter(destination) is screen


def test_every_bottom_screen_has_a_node_that_enters_it(model: NavigationModel) -> None:
    destinations = [
        MainIndexDestination(),
        SpeechIndexDestination(),
        SpeechWordsDestination(),
        NamesIndexDestination(),
        LocationsIndexDestination(),
        StatisticsDestination(),
        HistoryDestination(),
    ]
    assert {model.bottom_screen_on_enter(d) for d in destinations} == set(BottomScreen)


@pytest.mark.parametrize(
    "destination",
    [
        *_OTHER_DESTINATIONS,
        TitleDestination(fanta_info=fake_fanta_info()),
        WikiIndexDestination(),
        CorpusStatsDestination(),
        AtlasDestination(),
        LedgerDestination(),
        QuotesDestination(),
        SoundEffectsDestination(),
        CharactersDestination(),
        SignsDestination(),
        SplashesDestination(),
        SilhouettesDestination(),
        IrregularPanelsDestination(),
        _A_CHAPTER,
    ],
)
def test_enter_on_any_other_node_moves_into_no_bottom_screen(
    model: NavigationModel, destination: Destination | None
) -> None:
    assert model.bottom_screen_on_enter(destination) is None


@pytest.mark.parametrize(
    ("destination", "kind"),
    [
        (WikiIndexDestination(), ReopenKind.WIKI),
        (CorpusStatsDestination(), ReopenKind.CORPUS_STATS),
        (_A_CHAPTER, ReopenKind.DOCUMENT),
        (AtlasDestination(), ReopenKind.ATLAS),
        (LedgerDestination(), ReopenKind.LEDGER),
        (QuotesDestination(), ReopenKind.QUOTES),
        (SoundEffectsDestination(), ReopenKind.SOUND_EFFECTS),
        (CharactersDestination(), ReopenKind.CHARACTERS),
        (SignsDestination(), ReopenKind.SIGNS),
        (SplashesDestination(), ReopenKind.SPLASHES),
        (SilhouettesDestination(), ReopenKind.SILHOUETTES),
        (IrregularPanelsDestination(), ReopenKind.IRREGULAR_PANELS),
    ],
)
def test_go_back_onto_a_full_window_screens_node_opens_it_again(
    model: NavigationModel, destination: Destination, kind: ReopenKind
) -> None:
    assert model.reopens_on_back(destination) is kind


@pytest.mark.parametrize(
    "destination",
    [
        *_OTHER_DESTINATIONS,
        TitleDestination(fanta_info=fake_fanta_info()),
        MainIndexDestination(),
        StatisticsDestination(),
        HistoryDestination(),
        ArticleDestination(article_title=Titles.VOODOO_HOODOO, view_state=ViewStates.ON_INTRO_NODE),
    ],
)
def test_go_back_onto_any_other_node_reopens_nothing(
    model: NavigationModel, destination: Destination | None
) -> None:
    assert model.reopens_on_back(destination) is None


# --- purity check ----------------------------------------------------


def test_navigation_package_does_not_import_kivy() -> None:
    """Assert no module of core.navigation imports kivy — the point of the package."""
    offenders = {name for name in sys.modules if name == "kivy" or name.startswith("kivy.")}
    # A previous test in the suite may have imported kivy; we can't assert absolute
    # purity once the process has loaded it. Instead, assert that no module of the
    # core.navigation package references the kivy namespace in its globals. Every
    # submodule is walked, so a new one (or tree_spec, the largest) is not left out.
    package = barks_reader.core.navigation
    mod_names = [package.__name__] + [
        f"{package.__name__}.{m.name}" for m in pkgutil.iter_modules(package.__path__)
    ]
    assert "barks_reader.core.navigation.tree_spec" in mod_names
    for mod_name in mod_names:
        mod = importlib.import_module(mod_name)
        for attr_value in vars(mod).values():
            mod_attr = getattr(attr_value, "__module__", "")
            if isinstance(mod_attr, str):
                assert not mod_attr.startswith("kivy"), (
                    f"{mod_name} references kivy via {attr_value!r}; "
                    f"offenders-in-sys.modules={offenders}"
                )
