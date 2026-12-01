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

The wiki section asks the session's wiki index (`WikiSearch`), the Wiki Reader's own.
Building it reads every page, so it is built on a worker thread (`build_wiki_index`);
until it is, the section is one note saying so. A story the Titles section shows does
not have its wiki page listed again.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from barks_fantagraphics.comic_search import SearchMode
from barks_fantagraphics.search_query import has_query_syntax
from loguru import logger
from okf_reader.core.search import BREADCRUMB_SEP

from .search_focus import SearchScreenMode
from .wiki_integration import story_page_title, wiki_page_display_title

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_titles import Titles
    from barks_fantagraphics.comic_search import ComicSearch
    from barks_fantagraphics.tag_query import TagMatch
    from okf_reader.core.search import BundleSearcher, SearchHit

    from .wiki_search import WikiSearch

# Fewer characters than this list nothing, as in the title and tag searches.
MIN_TEXT_LEN = 2

# The most rows each section shows before its "more" row. Tuned by screenshot.
MAX_TITLES = 5
MAX_TAGS = 4
MAX_WORDS = 5
MAX_WIKI = 4

# A file the wiki index build waits for before it starts: for the GUI test of the wiki
# section's "searching" note, which makes the file once it has seen the note. A wait of
# so many seconds raced the test's typing on a slow machine. Unset, the build waits for
# nothing.
WIKI_BUILD_GATE_ENV_VAR = "BARKS_ALL_SEARCH_WIKI_GATE"
# How often the build looks for the file, and how many times before it goes on without
# it (two minutes): a file never made must not leave the section searching for good.
WIKI_BUILD_GATE_POLL_SECS = 0.05
WIKI_BUILD_GATE_MAX_POLLS = 2400


class SectionKind(StrEnum):
    """A section of the All list, named for the search its rows send the user on to."""

    TITLES = "titles"
    TAGS = "tags"
    WORDS = "words"
    WIKI = "wiki"


class WikiState(StrEnum):
    """Where the wiki index is: what the wiki section can list."""

    BUILDING = "building"
    READY = "ready"
    FAILED = "failed"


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


@dataclass(frozen=True, slots=True)
class WikiRow:
    """A wiki page the wiki search finds: pressed, it opens the Wiki Reader at the page.

    Attributes:
        hit: The page found.
        display: Its title as the app shows it (`wiki_page_display_title`).

    """

    hit: SearchHit
    display: str


@dataclass(frozen=True, slots=True)
class WikiNoteRow:
    """The wiki section while its index is not ready: building, or failed to build."""

    state: WikiState


type AllSearchRow = TitleRow | TagRow | WordRow | WordQueryRow | MoreRow | WikiRow | WikiNoteRow


@dataclass(frozen=True, slots=True)
class Section:
    """One search's part of the All list.

    Attributes:
        kind: Which search it is.
        rows: Its rows, ending with a `MoreRow` when `total` is more than it shows.
        total: How many things the search found in all (titles, tags, words or
            pages), shown or not; a query row or a note is not one of them.
        at_least: Whether the search stopped counting at `total`: there may be more
            (the wiki search's limit).

    """

    kind: SectionKind
    rows: tuple[AllSearchRow, ...]
    total: int
    at_least: bool = False


@dataclass(frozen=True, slots=True)
class AllSearchResult:
    """What the All search found for one text: its sections, in order, none empty.

    Attributes:
        text: What was typed.
        sections: The sections with anything in them, always in `SectionKind` order.
        wiki_state: Where the wiki index was, or None with no wiki to search.

    """

    text: str
    sections: tuple[Section, ...] = ()
    wiki_state: WikiState | None = None

    def counts(self) -> dict[SectionKind, int]:
        """Return how many things each search found, 0 for a section left out."""
        totals = {section.kind: section.total for section in self.sections}
        return {kind: totals.get(kind, 0) for kind in SectionKind}


class AllSearch:
    """Ask each search what it finds for a text, and keep a few of each.

    Args:
        comic_search: The searches the sections ask, the screen's own.
        wiki: The session's wiki index, or None to list no wiki section.

    """

    def __init__(self, comic_search: ComicSearch, wiki: WikiSearch | None = None) -> None:
        self._search = comic_search
        self._wiki = wiki
        # The searcher whose build failed: its section says so until the bundle changes,
        # or the Wiki Reader, which shares the searcher, builds its index after all.
        self._failed: BundleSearcher | None = None

    def _searcher_in_use(self) -> BundleSearcher | None:
        """Return the searcher over the wiki bundle the settings name now; None with none."""
        return None if self._wiki is None else self._wiki.current()

    def _wiki_in_use(self) -> tuple[BundleSearcher, WikiState] | None:
        """Return the searcher in use and where its index is, each read once; None with none."""
        searcher = self._searcher_in_use()
        return None if searcher is None else (searcher, self._state_of(searcher))

    def _state_of(self, searcher: BundleSearcher) -> WikiState:
        """Return where `searcher`'s index is: building, ready, or failed.

        Built comes first: the Wiki Reader shares the searcher, and its own build may
        succeed after the one here failed.
        """
        if searcher.is_ready:
            return WikiState.READY
        return WikiState.FAILED if searcher is self._failed else WikiState.BUILDING

    def wiki_index_build(self) -> Callable[[], WikiState] | None:
        """Return the wiki index's build, to run on a worker thread; None if none is wanted.

        Called on the UI thread: the searcher is the settings' bundle's as they are now,
        and the build, which reads every page, is all the worker does. Safe beside the
        Wiki Reader's own build of the same index: one waits for the other.
        """
        searcher = self._searcher_in_use()
        if searcher is None or self._state_of(searcher) is not WikiState.BUILDING:
            return None
        return partial(self._build_wiki_index, searcher)

    def _build_wiki_index(self, searcher: BundleSearcher) -> WikiState:
        """Build `searcher`'s index; ready, or failed, which its section then says."""
        _wait_for_the_build_gate()
        try:
            searcher.warm()
        except Exception:  # noqa: BLE001 — any failure is shown as a note, not raised
            logger.exception(f'All search: could not build the wiki index of "{searcher.bundle}".')
            self._failed = searcher
            return WikiState.FAILED
        return WikiState.READY

    def search(self, text: str) -> AllSearchResult:
        """Return what each search finds for `text`; nothing for under two characters.

        Args:
            text: What was typed in the All box.

        Returns:
            The sections with anything in them, in order: titles, tags, words, wiki.

        """
        wiki = self._wiki_in_use()  # read once: the wiki section is of this one, as it is
        wiki_state = None if wiki is None else wiki[1]
        if len(text.strip()) < MIN_TEXT_LEN:
            return AllSearchResult(text, wiki_state=wiki_state)
        titles = self._titles(text)
        sections = [titles, self._tags(text), self._words(text)]
        if wiki is not None:
            sections.append(self._wiki_section(text, *wiki, titles))
        return AllSearchResult(
            text, tuple(section for section in sections if section.rows), wiki_state
        )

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

    def _wiki_section(
        self, text: str, searcher: BundleSearcher, state: WikiState, titles: Section
    ) -> Section:
        """Return `searcher`'s pages for `text`, less the story pages the Titles rows show.

        Args:
            text: What was typed.
            searcher: The wiki's searcher.
            state: Where its index was when the result's `wiki_state` was read: read
                again here, a build ending in between gave a result saying "building"
                over a section of pages.
            titles: The Titles section, whose stories' pages are left out.

        """
        if state is not WikiState.READY:
            return Section(SectionKind.WIKI, (WikiNoteRow(state),), 0)
        found = searcher.search(text)
        # The search stops at its limit: a full list may not be all there is.
        at_least = len(found) >= searcher.limit
        shown = {row.title for row in titles.rows if isinstance(row, TitleRow)}
        # Whose page a hit is comes from the hit itself, its folder and title: looking
        # for each shown story's file was several disk checks on every keystroke.
        hits = [
            hit for hit in found if story_page_title({"title": hit.title}, hit.path) not in shown
        ]
        rows: list[AllSearchRow] = [
            WikiRow(hit, wiki_page_display_title(hit.title, hit.path)) for hit in hits[:MAX_WIKI]
        ]
        section = _capped(SectionKind.WIKI, text, rows, len(hits))
        return Section(section.kind, section.rows, section.total, at_least=at_least)


def _wait_for_the_build_gate() -> None:
    """Wait for the file `WIKI_BUILD_GATE_ENV_VAR` names, if it names one (worker thread)."""
    gate = os.environ.get(WIKI_BUILD_GATE_ENV_VAR)
    if not gate:
        return
    for _ in range(WIKI_BUILD_GATE_MAX_POLLS):
        if Path(gate).exists():
            return
        time.sleep(WIKI_BUILD_GATE_POLL_SECS)


def wiki_row_detail(row: WikiRow) -> str:
    """Return where a wiki page sits: the last folder of its breadcrumb, e.g. "Characters"."""
    return row.hit.breadcrumb.rsplit(BREADCRUMB_SEP, 1)[-1]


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
    """Return where a row sends the user; None for a row that opens something, or a note.

    A tag or a word is picked in its search, listing its stories; the query row is run
    in Words; a "more" row puts the text in its search's box, to list everything. A
    story's row opens the story, and a wiki row, or "more wiki pages", the Wiki Reader.
    """
    match row:
        case TitleRow() | WikiRow() | WikiNoteRow():
            return None
        case MoreRow(kind=SectionKind.WIKI):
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
