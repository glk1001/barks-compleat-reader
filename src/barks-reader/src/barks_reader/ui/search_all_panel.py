"""The All search's list: a section a search, its heading over its rows.

`AllSearchPanel` is the part of the search screen that shows the All search
(docs/plans/search-everything.md). The screen owns one, gives it the All mode's list
layout, and tells it what to do when a row is pressed; the panel asks `AllSearch` on
every keystroke, logs what each search found, and builds the list. A story's row opens
the story; every other row hands the user on to another search (`hand_off_for`). The screen's keys
walk the list as they walk the title search's: `rows` hands it the rows they stop on,
which the headings are not.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_fantagraphics.comic_book_info import COVERS_SET
from loguru import logger

from barks_reader.core import log_markers
from barks_reader.core.all_search import (
    MoreRow,
    SectionKind,
    TagRow,
    TitleRow,
    WordQueryRow,
    WordRow,
    hand_off_for,
)
from barks_reader.core.search_state import title_row_detail

from .search_widgets import (
    COVER_ROW_TEXT,
    _AllSectionHeading,
    _SearchResultButton,
    _show_from_the_top,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from barks_fantagraphics.barks_titles import Titles
    from kivy.uix.boxlayout import BoxLayout

    from barks_reader.core.all_search import AllSearch, AllSearchRow, HandOff, Section

# Each section's name, in its heading and in the "more" row that sends the text on.
SECTION_NAMES: dict[SectionKind, str] = {
    SectionKind.TITLES: "Titles",
    SectionKind.TAGS: "Tags",
    SectionKind.WORDS: "Words",
}


def heading_text(section: Section) -> str:
    """Return a section's heading: its name, and how many its search found ("Titles (15)")."""
    name = SECTION_NAMES[section.kind]
    return f"{name} ({section.total})" if section.total else name


def row_text(row: AllSearchRow) -> str:
    """Return what a row says: a story, a tag, a word, or where the text will be sent."""
    match row:
        case TitleRow():
            return COVER_ROW_TEXT if row.title in COVERS_SET else row.display
        case TagRow():
            return row.match.label
        case WordRow():
            return row.word
        case WordQueryRow():
            return f'Search Words for "{row.text}"'
        case MoreRow():
            name = SECTION_NAMES[row.kind]
            return f'More {name.lower()}: search {name} for "{row.text}"'


def row_detail(row: AllSearchRow) -> str:
    """Return what a row says faintly at its right: a story's issue and year, a tag's stories."""
    match row:
        case TitleRow():
            return title_row_detail(row.display)
        case TagRow():
            count = row.match.title_count
            return f"{count} {'story' if count == 1 else 'stories'}"
        case _:
            return ""


class AllSearchPanel:
    """The All list: what each search finds for the box's text, a section each.

    Args:
        layout: The All mode's list, which the panel fills.
        search: Asks each search what it finds.
        on_title: Called with a story row's display title when the row is pressed.
        on_hand_off: Called with where any other row sends the user, when it is pressed.
        on_row_released: Called with a row's button when it is pressed, before
            `on_title` or `on_hand_off`: the screen marks it as the row last opened.
        on_listed: Called with the stories listed, whenever the list is built: the
            screen's background goes through them.

    """

    def __init__(
        self,
        layout: BoxLayout,
        search: AllSearch,
        *,
        on_title: Callable[[str], None],
        on_hand_off: Callable[[HandOff], None],
        on_row_released: Callable[[_SearchResultButton], None],
        on_listed: Callable[[list[Titles]], None],
    ) -> None:
        self._layout = layout
        self._search = search
        self._on_title = on_title
        self._on_hand_off = on_hand_off
        self._on_row_released = on_row_released
        self._on_listed = on_listed
        # The row last pressed, by key or mouse: where Go Back to All puts the keys,
        # whatever another search has pressed since. None once the list is rebuilt.
        self.last_pressed: _SearchResultButton | None = None

    def show(self, text: str) -> None:
        """List what each search finds for `text`, and log what each found.

        Logged on every keystroke, whatever it finds: a GUI test typing waits on it.
        """
        result = self._search.search(text)
        counts = result.counts()
        logger.debug(
            log_markers.ALL_SEARCH_RESULTS.format(
                text=text,
                titles=counts[SectionKind.TITLES],
                tags=counts[SectionKind.TAGS],
                words=counts[SectionKind.WORDS],
            )
        )

        self._layout.clear_widgets()
        self.last_pressed = None
        titles: list[Titles] = []
        for section in result.sections:
            self._layout.add_widget(_AllSectionHeading(text=heading_text(section)))
            for i, row in enumerate(section.rows):
                self._layout.add_widget(self._make_row(row, i))
                if isinstance(row, TitleRow):
                    titles.append(row.title)
        _show_from_the_top(self._layout)
        self._on_listed(titles)

    def rows(self) -> list[_SearchResultButton]:
        """Return the rows the keys stop on, top to bottom: every row but the headings."""
        return [
            child
            for child in reversed(self._layout.children)
            if isinstance(child, _SearchResultButton)
        ]

    def _make_row(self, row: AllSearchRow, row_index: int) -> _SearchResultButton:
        button = _SearchResultButton(
            text=row_text(row),
            row_index=row_index,
            detail=row_detail(row),
            is_cover=isinstance(row, TitleRow) and row.title in COVERS_SET,
        )
        button.bind(on_release=lambda b, r=row: self._on_pressed(b, r))
        return button

    def _on_pressed(self, button: _SearchResultButton, row: AllSearchRow) -> None:
        """Open a story row's story, or hand the user on to the search another row is for."""
        self.last_pressed = button
        self._on_row_released(button)
        hand_off = hand_off_for(row)
        if hand_off is None:
            assert isinstance(row, TitleRow)
            self._on_title(row.display)
        else:
            self._on_hand_off(hand_off)
