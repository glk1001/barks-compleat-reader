"""The All search's list: a section a search, its heading over its rows.

`AllSearchPanel` is the part of the search screen that shows the All search
(docs/plans/search-everything.md). The screen owns one, gives it the All mode's list
layout, and tells it what to do when a row is pressed; the panel asks `AllSearch` on
every keystroke, logs what each search found, and builds the list. A story's row opens
the story, and a wiki row the Wiki Reader; every other row hands the user on to another
search (`hand_off_for`). The screen's keys walk the list as they walk the title
search's: `rows` hands it the rows they stop on, which the headings and notes are not.

The wiki index is built on a worker thread the first time it is wanted (`warm_wiki`);
its section says so meanwhile, and once it is built that section alone is listed again:
the rows above it, the one last pressed and the one the keys are on, stay as they are.
"""

from __future__ import annotations

import threading
from typing import TYPE_CHECKING

from kivy.clock import Clock
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.all_search import (
    MoreRow,
    SectionKind,
    TagRow,
    TitleRow,
    WikiNoteRow,
    WikiRow,
    WikiState,
    WordQueryRow,
    WordRow,
    hand_off_for,
    wiki_row_detail,
)

from .search_widgets import (
    _AllSectionHeading,
    _SearchResultButton,
    _show_from_the_top,
    story_row,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from barks_fantagraphics.barks_titles import Titles
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.widget import Widget

    from barks_reader.core.all_search import (
        AllSearch,
        AllSearchResult,
        AllSearchRow,
        HandOff,
        Section,
    )

# Each section's name, in its heading and in the "more" row that sends the text on.
SECTION_NAMES: dict[SectionKind, str] = {
    SectionKind.TITLES: "Titles",
    SectionKind.TAGS: "Tags",
    SectionKind.WORDS: "Words",
    SectionKind.WIKI: "Wiki",
}

# Every row but a story's, which `story_row` makes as the title search's is made.
type OtherRow = TagRow | WordRow | WordQueryRow | MoreRow | WikiRow | WikiNoteRow

# What the wiki section says while it cannot list pages.
WIKI_NOTES: dict[WikiState, str] = {
    WikiState.BUILDING: "Wiki: searching…",
    WikiState.FAILED: "Wiki search unavailable",
}


def heading_text(section: Section) -> str:
    """Return a section's heading: its name, and how many its search found ("Titles (15)").

    A count the search stopped at is "or more": "Wiki (50+)".
    """
    name = SECTION_NAMES[section.kind]
    if not section.total:
        return name
    return f"{name} ({section.total}{'+' if section.at_least else ''})"


def wiki_count(result: AllSearchResult) -> str:
    """Return the wiki's part of the results line: a count, its index's state, or "no"."""
    match result.wiki_state:
        case None:
            return "no"
        case WikiState.READY:
            return str(result.counts()[SectionKind.WIKI])
        case state:
            return str(state)


def row_text(row: OtherRow) -> str:
    """Return what a row says: a tag, a word, a page, a note, or where the text will be sent."""
    match row:
        case TagRow():
            text = row.match.label
        case WordRow():
            text = row.word
        case WordQueryRow():
            text = f'Search Words for "{row.text}"'
        case MoreRow(kind=SectionKind.WIKI):
            text = f'More wiki pages: search the wiki for "{row.text}"'
        case MoreRow():
            name = SECTION_NAMES[row.kind]
            text = f'More {name.lower()}: search {name} for "{row.text}"'
        case WikiRow():
            text = row.display
        case WikiNoteRow():
            text = WIKI_NOTES[row.state]
    return text


def row_detail(row: OtherRow) -> str:
    """Return what a row says faintly at its right: a tag's stories, a page's place."""
    match row:
        case TagRow():
            count = row.match.title_count
            return f"{count} {'story' if count == 1 else 'stories'}"
        case WikiRow():
            return wiki_row_detail(row)
        case _:
            return ""


class AllSearchPanel:
    """The All list: what each search finds for the box's text, a section each.

    Args:
        layout: The All mode's list, which the panel fills.
        search: Asks each search what it finds.
        on_title: Called with a story row's display title when the row is pressed.
        on_wiki: Called with a wiki row's page, or with the text for "more wiki
            pages", when the row is pressed: the Wiki Reader opens on it.
        on_hand_off: Called with where any other row sends the user, when it is pressed.
        on_row_released: Called with a row's button when it is pressed, before
            the call it makes: the screen marks it as the row last opened.
        on_listed: Called with the stories listed, whenever the list is built: the
            screen's background goes through them.

    """

    def __init__(
        self,
        layout: BoxLayout,
        search: AllSearch,
        *,
        on_title: Callable[[str], None],
        on_wiki: Callable[[Path | None, str | None], None],
        on_hand_off: Callable[[HandOff], None],
        on_row_released: Callable[[_SearchResultButton], None],
        on_listed: Callable[[list[Titles]], None],
    ) -> None:
        self._layout = layout
        self._search = search
        self._on_title = on_title
        self._on_wiki = on_wiki
        self._on_hand_off = on_hand_off
        self._on_row_released = on_row_released
        self._on_listed = on_listed
        # The row last pressed, by key or mouse: where Go Back to All puts the keys,
        # whatever another search has pressed since. None once the list is rebuilt.
        self.last_pressed: _SearchResultButton | None = None
        self._text = ""
        self._wiki_warming = False
        # The wiki section's heading and rows, the list's last: replaced alone once built.
        self._wiki_widgets: list[Widget] = []

    def warm_wiki(self) -> None:
        """Start building the wiki index on a worker thread, if it is wanted and not begun.

        It reads every page, about a second here and over five on the Windows VM; the
        Wiki Reader's own build of the same index waits for it, or it for that one.
        """
        if self._wiki_warming:
            return
        build = self._search.wiki_index_build()
        if build is None:
            return
        self._wiki_warming = True
        logger.info(log_markers.ALL_SEARCH_WIKI_INDEX.format(state=WikiState.BUILDING))
        threading.Thread(target=self._build_wiki_index, args=(build,), daemon=True).start()

    def _build_wiki_index(self, build: Callable[[], WikiState]) -> None:
        """Worker thread: build the index, then list the wiki again on the UI thread."""
        state = build()
        Clock.schedule_once(lambda _dt: self._wiki_index_done(state))

    def _wiki_index_done(self, state: WikiState) -> None:
        """List the wiki's section again, the rest of the list as it is (UI thread).

        A bundle set while this one's index was built has an index still to build:
        that build starts here, not at the next keystroke, and the section is listed
        as searching until it ends.

        The index's end is logged last, the section listed: a GUI test that waited for
        the line and then counted the lists once counted before this one was logged.
        """
        self._wiki_warming = False
        if self._text:
            self._list_the_wiki_again()
        logger.info(log_markers.ALL_SEARCH_WIKI_INDEX.format(state=state))
        self.warm_wiki()

    def _list_the_wiki_again(self) -> None:
        """Search the text shown again and replace the wiki's section alone."""
        result = self._search_and_log(self._text)
        for widget in self._wiki_widgets:
            self._layout.remove_widget(widget)
        self._wiki_widgets = []
        for section in result.sections:
            if section.kind is SectionKind.WIKI:
                self._wiki_widgets = self._add_section(section)

    def show(self, text: str) -> None:
        """List what each search finds for `text`, and log what each found.

        Logged on every keystroke, whatever it finds: a GUI test typing waits on it.
        """
        self._text = text
        result = self._search_and_log(text)
        if result.wiki_state is WikiState.BUILDING:
            self.warm_wiki()  # a bundle set since All was first shown

        self._layout.clear_widgets()
        self.last_pressed = None
        self._wiki_widgets = []
        titles: list[Titles] = []
        for section in result.sections:
            widgets = self._add_section(section)
            if section.kind is SectionKind.WIKI:
                self._wiki_widgets = widgets
            titles.extend(row.title for row in section.rows if isinstance(row, TitleRow))
        _show_from_the_top(self._layout)
        self._on_listed(titles)

    def _search_and_log(self, text: str) -> AllSearchResult:
        """Return what each search finds for `text`, having logged what each found."""
        result = self._search.search(text)
        counts = result.counts()
        logger.debug(
            log_markers.ALL_SEARCH_RESULTS.format(
                text=text,
                titles=counts[SectionKind.TITLES],
                tags=counts[SectionKind.TAGS],
                words=counts[SectionKind.WORDS],
                wiki=wiki_count(result),
            )
        )
        return result

    def _add_section(self, section: Section) -> list[Widget]:
        """Add a section to the end of the list, its heading over its rows; return them."""
        widgets: list[Widget] = [_AllSectionHeading(text=heading_text(section))]
        widgets.extend(self._make_row(row, i) for i, row in enumerate(section.rows))
        for widget in widgets:
            self._layout.add_widget(widget)
        return widgets

    def rows(self) -> list[_SearchResultButton]:
        """Return the rows the keys stop on, top to bottom: every row but headings and notes."""
        return [
            child
            for child in reversed(self._layout.children)
            if isinstance(child, _SearchResultButton) and not child.disabled
        ]

    def _make_row(self, row: AllSearchRow, row_index: int) -> _SearchResultButton:
        if isinstance(row, TitleRow):
            button = story_row(row.display, row_index)
        else:
            button = _SearchResultButton(
                text=row_text(row),
                row_index=row_index,
                detail=row_detail(row),
                disabled=isinstance(row, WikiNoteRow),
            )
        button.bind(on_release=lambda b, r=row: self._on_pressed(b, r))
        return button

    def _on_pressed(self, button: _SearchResultButton, row: AllSearchRow) -> None:
        """Open a story or a wiki page, or hand the user on to the search a row is for."""
        self.last_pressed = button
        self._on_row_released(button)
        match row:
            case TitleRow():
                self._on_title(row.display)
            case WikiRow():
                logger.info(log_markers.ALL_SEARCH_WIKI_OPENED.format(title=row.display))
                self._on_wiki(row.hit.path, None)
            case MoreRow(kind=SectionKind.WIKI):
                logger.info(log_markers.ALL_SEARCH_WIKI_SEARCHED.format(text=row.text))
                self._on_wiki(None, row.text)
            case _:
                hand_off = hand_off_for(row)
                if hand_off is not None:
                    self._on_hand_off(hand_off)
