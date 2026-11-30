"""The All search: what each of the other searches would find for one text, a few of each.

Kivy-free. All is a router, not a search of its own (docs/plans/search-everything.md):
the titles, tags and words a text finds are different things with no common score, so
each keeps a section of its own, in a fixed order, and a row sends the user on to the
search it came from. Every section is capped, and followed by a "more" row when its
search found more than it shows.

Each section asks `ComicSearch` exactly what its own search mode asks, so All lists
what that mode would: the titles of `SearchMode.TITLE` (an issue such as "FC 178"
lists its stories), the tags the tag box lists, and the words the word box lists,
with its "Search for:" row offered by the same rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from barks_fantagraphics.comic_search import SearchMode
from barks_fantagraphics.search_query import has_query_syntax

from .search_focus import SearchScreenMode

if TYPE_CHECKING:
    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comic_search import ComicSearch
    from barks_fantagraphics.tag_query import TagMatch

# Fewer characters than this list nothing, as in the title and tag searches.
MIN_TEXT_LEN = 2

# The most rows each section shows before its "more" row. Tuned by screenshot.
MAX_TITLES = 5
MAX_TAGS = 4
MAX_WORDS = 5


class SectionKind(StrEnum):
    """A section of the All list, named for the search its rows send the user on to."""

    TITLES = "titles"
    TAGS = "tags"
    WORDS = "words"


@dataclass(frozen=True, slots=True)
class TitleRow:
    """A story the title search finds: pressed, it opens the story's title view.

    Attributes:
        title: The story.
        display: Its title as shown, as the title search shows it.

    """

    title: Titles
    display: str


@dataclass(frozen=True, slots=True)
class TagRow:
    """A tag or tag group the tag search finds: pressed, it lists its stories in Tags."""

    match: TagMatch


@dataclass(frozen=True, slots=True)
class WordRow:
    """A word the word search finds: pressed, it lists the stories saying it in Words."""

    word: str


@dataclass(frozen=True, slots=True)
class WordQueryRow:
    """The text as a query to run in Words, as the word box offers it ("Search for:")."""

    text: str


@dataclass(frozen=True, slots=True)
class MoreRow:
    """The section's search found more than it shows: pressed, that search gets the text.

    Attributes:
        kind: The section, and the search the text goes to.
        text: What was typed.

    """

    kind: SectionKind
    text: str


type AllSearchRow = TitleRow | TagRow | WordRow | WordQueryRow | MoreRow


@dataclass(frozen=True, slots=True)
class Section:
    """One search's part of the All list.

    Attributes:
        kind: Which search it is.
        rows: Its rows, ending with a `MoreRow` when `total` is more than it shows.
        total: How many things the search found in all (titles, tags or words),
            shown or not; a query row is not one of them.

    """

    kind: SectionKind
    rows: tuple[AllSearchRow, ...]
    total: int


@dataclass(frozen=True, slots=True)
class AllSearchResult:
    """What the All search found for one text: its sections, in order, none empty.

    Attributes:
        text: What was typed.
        sections: The sections with anything in them, always in `SectionKind` order.

    """

    text: str
    sections: tuple[Section, ...] = ()

    def counts(self) -> dict[SectionKind, int]:
        """Return how many things each search found, 0 for a section left out."""
        totals = {section.kind: section.total for section in self.sections}
        return {kind: totals.get(kind, 0) for kind in SectionKind}


class AllSearch:
    """Ask each search what it finds for a text, and keep a few of each.

    Args:
        comic_search: The searches the sections ask, the screen's own.

    """

    def __init__(self, comic_search: ComicSearch) -> None:
        self._search = comic_search

    def search(self, text: str) -> AllSearchResult:
        """Return what each search finds for `text`; nothing for under two characters.

        Args:
            text: What was typed in the All box.

        Returns:
            The sections with anything in them, in order: titles, tags, words.

        """
        if len(text.strip()) < MIN_TEXT_LEN:
            return AllSearchResult(text)
        sections = (self._titles(text), self._tags(text), self._words(text))
        return AllSearchResult(text, tuple(section for section in sections if section.rows))

    def _titles(self, text: str) -> Section:
        found = self._search.search(text, SearchMode.TITLE)
        rows: list[AllSearchRow] = [
            TitleRow(title, display)
            for title, display in zip(
                found.titles[:MAX_TITLES], found.title_strings[:MAX_TITLES], strict=True
            )
        ]
        return _capped(SectionKind.TITLES, text, rows, len(found.titles))

    def _tags(self, text: str) -> Section:
        matches = self._search.get_tags_matching(text)
        rows: list[AllSearchRow] = [TagRow(match) for match in matches[:MAX_TAGS]]
        return _capped(SectionKind.TAGS, text, rows, len(matches))

    def _words(self, text: str) -> Section:
        matches = self._search.get_words_matching(text, limit=MAX_WORDS)
        rows: list[AllSearchRow] = []
        # Query syntax, or text no word matches, is a query to run: the word box's rule
        # for its "Search for:" row, offered first as it is there.
        if has_query_syntax(text) or not matches.total:
            rows.append(WordQueryRow(text))
        rows.extend(WordRow(word) for word in matches.words)
        return _capped(SectionKind.WORDS, text, rows, matches.total)


@dataclass(frozen=True, slots=True)
class HandOff:
    """Where a row sends the user: a search, what goes in its box, and what is done there.

    Attributes:
        mode: The search the text goes to.
        text: What goes in its box.
        pick: Whether the text is then picked from that search's list (a tag, a word),
            listing its stories.
        run: Whether the text is then run there as a query.

    """

    mode: SearchScreenMode
    text: str
    pick: bool = False
    run: bool = False


_MODE_OF_SECTION: dict[SectionKind, SearchScreenMode] = {
    SectionKind.TITLES: SearchScreenMode.TITLE,
    SectionKind.TAGS: SearchScreenMode.TAG,
    SectionKind.WORDS: SearchScreenMode.WORD,
}


def hand_off_for(row: AllSearchRow) -> HandOff | None:
    """Return where a row sends the user; None for a story's row, which opens the story.

    A tag or a word is picked in its search, listing its stories; the query row is run
    in Words; a "more" row puts the text in its search's box, to list everything.
    """
    match row:
        case TitleRow():
            return None
        case TagRow():
            return HandOff(SearchScreenMode.TAG, row.match.label, pick=True)
        case WordRow():
            return HandOff(SearchScreenMode.WORD, row.word, pick=True)
        case WordQueryRow():
            return HandOff(SearchScreenMode.WORD, row.text, run=True)
        case MoreRow():
            return HandOff(_MODE_OF_SECTION[row.kind], row.text)


def _capped(kind: SectionKind, text: str, rows: list[AllSearchRow], total: int) -> Section:
    """Return the section of `rows`, with a "more" row if its search found more than they."""
    shown = sum(1 for row in rows if not isinstance(row, WordQueryRow))
    if total > shown:
        rows = [*rows, MoreRow(kind, text)]
    return Section(kind, tuple(rows), total)
