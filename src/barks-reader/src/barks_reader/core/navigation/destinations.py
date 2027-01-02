"""Destination descriptors — the Kivy-free navigation domain.

A `Destination` identifies a navigable item in the reader. Tree-view nodes hold a
destination; the `NavigationModel` consumes them to answer policy questions
(view state, auto-select, tag context) without knowing about widgets.

Subclasses fall into two groups:

1. Payload-bearing destinations (`TitleDestination`, `YearRangeDestination`,
   `TagDestination`, ...): frozen dataclasses carrying the minimum domain data
   needed to reconstruct navigation decisions.
2. No-payload singletons (`IntroDestination`, `StoriesDestination`, ...): one
   class per kind so pattern matching in `NavigationModel.view_state_for` reads
   cleanly without enum tag dispatch.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from barks_fantagraphics.barks_tags import TagCategories, TagGroups, Tags
    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.fanta_comics_info import FantaComicBookInfo

    from barks_reader.core.document_chapters import DocumentChapter
    from barks_reader.core.this_month import MonthDate

    from .view_states import ViewStates


@dataclass(frozen=True, slots=True)
class Destination:
    """Base class for every navigable item. Subclasses are the concrete kinds."""


# --- Root / container destinations (no payload) -------------------------


@dataclass(frozen=True, slots=True)
class IntroDestination(Destination):
    """The 'Introduction' parent node at the tree root."""


@dataclass(frozen=True, slots=True)
class IntroDocDestination(Destination):
    """The 'The Compleat Barks Reader' intro document (opens the document reader)."""


@dataclass(frozen=True, slots=True)
class HowToDocDestination(Destination):
    """The Introduction's How To document (opens the document reader, as the dots menu does)."""


@dataclass(frozen=True, slots=True)
class CorpusStatsDestination(Destination):
    """The Introduction's 'By the Numbers' corpus statistics page."""


@dataclass(frozen=True, slots=True)
class IllustratedHistoryDestination(Destination):
    """The Introduction's 'A Short Illustrated History' node, parent of its chapters."""


@dataclass(frozen=True, slots=True)
class StoriesDestination(Destination):
    """The 'The Stories' parent node."""


@dataclass(frozen=True, slots=True)
class ChronologicalDestination(Destination):
    """The 'Chronological' container under Stories."""


@dataclass(frozen=True, slots=True)
class AllSeriesDestination(Destination):
    """The 'Series' container under Stories (parent of every individual series)."""


@dataclass(frozen=True, slots=True)
class CategoriesDestination(Destination):
    """The 'Categories' container under Stories."""


@dataclass(frozen=True, slots=True)
class ExplorationsDestination(Destination):
    """The 'Explorations' container under Stories: the atlas, the quote books, the walls."""


@dataclass(frozen=True, slots=True)
class AtlasDestination(Destination):
    """The 'Atlas' node under Explorations: the stories by where they go, on a map."""


@dataclass(frozen=True, slots=True)
class LedgerDestination(Destination):
    """'Dollars and Cents' node under Explorations: the sums of money the stories speak of."""


@dataclass(frozen=True, slots=True)
class QuotesDestination(Destination):
    """'Quotable Barks' node under Explorations: the best lines of the stories."""


@dataclass(frozen=True, slots=True)
class SoundEffectsDestination(Destination):
    """'Sound Effects' node under Explorations: the wall of the noises Barks lettered."""


@dataclass(frozen=True, slots=True)
class CharactersDestination(Destination):
    """'Characters' node under Explorations: the wall of the characters Barks drew."""


@dataclass(frozen=True, slots=True)
class SignsDestination(Destination):
    """'Signs and Headlines' node under Explorations: the wall of what Barks lettered in a scene."""


@dataclass(frozen=True, slots=True)
class SplashesDestination(Destination):
    """'Splashes' node under Explorations: the wall of the best splash pages."""


@dataclass(frozen=True, slots=True)
class SilhouettesDestination(Destination):
    """'Silhouettes' node under Explorations: the wall of the best silhouettes."""


@dataclass(frozen=True, slots=True)
class IrregularPanelsDestination(Destination):
    """'Irregular Panels' node under Explorations: the wall of irregular panels."""


@dataclass(frozen=True, slots=True)
class SearchDestination(Destination):
    """The 'Search' parent node."""


@dataclass(frozen=True, slots=True)
class AllSearchDestination(Destination):
    """The 'All' child of Search: one box over the titles, tags, words and wiki."""


@dataclass(frozen=True, slots=True)
class TitleSearchDestination(Destination):
    """The 'Title Search' child of Search."""


@dataclass(frozen=True, slots=True)
class TagSearchDestination(Destination):
    """The 'Tag Search' child of Search."""


@dataclass(frozen=True, slots=True)
class WordSearchDestination(Destination):
    """The 'Word Search' child of Search."""


@dataclass(frozen=True, slots=True)
class ReadingDestination(Destination):
    """The 'Reading' parent node (Continue reading, Choose for me, Playlists, History)."""


@dataclass(frozen=True, slots=True)
class ContinueReadingDestination(Destination):
    """The 'Continue reading' node under Reading: the stories left mid-way."""


@dataclass(frozen=True, slots=True)
class HistoryDestination(Destination):
    """The 'History' node under Reading."""


@dataclass(frozen=True, slots=True)
class ChooseForMeDestination(Destination):
    """The 'Choose for me' container under Reading."""


@dataclass(frozen=True, slots=True)
class OnlyUnreadDestination(Destination):
    """The tick row that heads 'Choose for me': pick only from the stories not yet started."""


@dataclass(frozen=True, slots=True)
class PlaylistsDestination(Destination):
    """The 'Playlists' container under Reading (parent of every curated playlist)."""


@dataclass(frozen=True, slots=True)
class AppendixDestination(Destination):
    """The 'Appendix' parent node."""


@dataclass(frozen=True, slots=True)
class StatisticsDestination(Destination):
    """The 'Statistics' appendix entry."""


@dataclass(frozen=True, slots=True)
class WhyUncensoredDocDestination(Destination):
    """The 'Why Uncensored?' appendix entry, an essay (opens the document reader)."""


@dataclass(frozen=True, slots=True)
class CensorshipFixesDocDestination(Destination):
    """The 'Censorship Fixes' appendix entry (opens the document reader)."""


@dataclass(frozen=True, slots=True)
class IndexDestination(Destination):
    """The 'Index' parent node."""


@dataclass(frozen=True, slots=True)
class MainIndexDestination(Destination):
    """The 'Main' index child."""


@dataclass(frozen=True, slots=True)
class SpeechIndexDestination(Destination):
    """The 'Speech' index child."""


@dataclass(frozen=True, slots=True)
class SpeechWordsDestination(Destination):
    """The 'Words' child under Speech index."""


@dataclass(frozen=True, slots=True)
class NamesIndexDestination(Destination):
    """The 'Names' index child."""


@dataclass(frozen=True, slots=True)
class LocationsIndexDestination(Destination):
    """The 'Locations' index child."""


@dataclass(frozen=True, slots=True)
class WikiIndexDestination(Destination):
    """The 'Carl Barks Wiki' index child (opens the wiki reader screen)."""


# --- Payload-bearing destinations ----------------------------------------


class YearRangeKind(StrEnum):
    """Which tree section the year range lives under."""

    CHRONO = "chrono"
    CS = "cs"
    US = "us"
    ONE_PAGER = "one_pager"
    COVER = "cover"
    TAG = "tag"  # A year group of a tag's titles (`TagYearRangeDestination`).


@dataclass(frozen=True, slots=True)
class YearRangeDestination(Destination):
    """A year-range container node under Chronological, CS, or US."""

    start: int
    end: int
    kind: YearRangeKind = YearRangeKind.CHRONO


@dataclass(frozen=True, slots=True)
class SeriesDestination(Destination):
    """A top-level series container (CS, DDA, USA, DDS, USS, GG, MISC)."""

    series_name: str


@dataclass(frozen=True, slots=True)
class CategoryDestination(Destination):
    """A tag-category container (e.g., 'Characters', 'Places')."""

    category: str


@dataclass(frozen=True, slots=True)
class TagGroupDestination(Destination):
    """A TagGroup container (e.g., TagGroups.AFRICA)."""

    tag_group: TagGroups


@dataclass(frozen=True, slots=True)
class TagDestination(Destination):
    """A single Tag container (e.g., Tags.AIRPLANES)."""

    tag: Tags


@dataclass(frozen=True, slots=True)
class TagYearRangeDestination(Destination):
    """A year-range group of a long tag's titles (e.g., Tags.SPLASH_FULL, 1953-1956)."""

    tag: Tags
    start: int
    end: int

    @property
    def kind(self) -> YearRangeKind:
        """The kind every year-range node has, for the tree builder's node widths."""
        return YearRangeKind.TAG


@dataclass(frozen=True, slots=True)
class RandomTitlesDestination(Destination):
    """A 'Choose for me' filter node showing a fresh random title sample.

    The sample is scoped by `year_range` (inclusive submitted-year range, the
    decade nodes), `tag` (the 'With <character>' nodes), or `category` (the
    'From favourites' node, aggregating every tag in the category). All None
    means all titles ('Surprise me'). The tick row that heads 'Choose for me'
    (`OnlyUnreadDestination`) narrows every node's sample, not its view.
    """

    year_range: tuple[int, int] | None = None
    tag: Tags | None = None
    category: TagCategories | None = None


@dataclass(frozen=True, slots=True)
class PlaylistDestination(Destination):
    """A single curated playlist under 'Playlists'.

    Carries the playlist's stable id rather than the `Playlist` itself so that
    `ViewRequest` — which the view pipeline consumes — stays a bag of plain values.
    """

    playlist_id: str


@dataclass(frozen=True, slots=True)
class ThisMonthDestination(Destination):
    """'<Month> in Barks' under 'Reading', or one of its two groups.

    `dated_by` is None on the month's own node and names the date a group goes by:
    the stories submitted in the month, or those on sale in it. All three share the
    month's view.
    """

    month: int
    dated_by: MonthDate | None = None


@dataclass(frozen=True, slots=True)
class TitleDestination(Destination):
    """A leaf: a specific comic title."""

    fanta_info: FantaComicBookInfo


@dataclass(frozen=True, slots=True)
class ArticleDestination(Destination):
    """A non-comic article opened via the comic reader (Rich Tommaso, Don Ault, etc.)."""

    view_state: ViewStates
    article_title: Titles


@dataclass(frozen=True, slots=True)
class DocumentDestination(Destination):
    """A folder of page images opened in the document reader (an illustrated-history chapter).

    `view_state` is the view the node shows, and the one the main screen returns to when
    the document closes. (`ViewRequest` never carries the folder, so it is a `Path`.)
    `chapters` are the parts the document is one of, in reading order, which the reader
    turns on into at either end; none for a document that stands alone.
    """

    view_state: ViewStates
    doc_dir: Path
    title: str
    chapters: tuple[DocumentChapter, ...] = ()
