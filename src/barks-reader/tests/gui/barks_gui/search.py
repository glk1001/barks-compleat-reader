"""Search-screen moves: typing a query, and picking results from the keyboard.

Return in the search box hands the keyboard to the first result row (or the
first chip, in tag and word mode); Down walks the rows and Right on a word row
moves to its speech balloon. Every move waits on the focus line the app logs
for it, and every pick on the line naming what it landed on, so a layout change
fails the test instead of quietly picking a different story. Nothing here
clicks: the rows were once reached by pixel, which tied the suite to one window
size and broke whenever the screen was rearranged.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from barks_fantagraphics.search_query import has_query_syntax
from barks_gui import expected
from barks_reader.core import log_markers as markers
from barks_reader.core.all_search import MAX_TAGS, MAX_TITLES, MAX_WORDS, SectionKind
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from gui_driver import Driver

# The box takes the keyboard a moment after Return asks for it, and logs when it has.
SEARCH_BOX_FOCUSED = pattern(markers.SEARCH_BOX_FOCUS, mode=re.compile(r"\w+"), state="focused")
# Either way: the box logs taking the keyboard and losing it.
_SEARCH_BOX_FOCUS_CHANGED = pattern(
    markers.SEARCH_BOX_FOCUS, mode=re.compile(r"\w+"), state=re.compile(r"\w+")
)

# The wiki's search index is built off the UI thread, by the All search or by the wiki's
# own box: under a second here, over 5 s on the Windows VM. It gets its own wait, so a
# slow build is told apart from results that never came (a test that typed at once
# waited 15 s for both).
WIKI_INDEX_TIMEOUT = 60
# The All search's build of it, begun when All is first shown, and its end.
ALL_WIKI_INDEX_BUILDING = pattern(markers.ALL_SEARCH_WIKI_INDEX, state="building")
ALL_WIKI_INDEX_READY = pattern(markers.ALL_SEARCH_WIKI_INDEX, state="ready")


def section_rows(found: int, cap: int) -> int:
    """Return how many rows an All section of `found` things shows: `cap`, then its "more" row."""
    return min(found, cap) + (found > cap)


def all_rows_above(text: str, section: SectionKind) -> int:
    """Return how many rows the All list has above `section`'s first, for `text`.

    The sections come in `SectionKind` order, each as many rows as `section_rows` says;
    Words has one more, its query row, when the text is a query or no word matches it.
    A heading is no row: the keys pass it by.
    """
    words = len(expected.words_matching(text))
    rows_of = {
        SectionKind.TITLES: section_rows(expected.title_search_count(text), MAX_TITLES),
        SectionKind.TAGS: section_rows(len(expected.tags_matching(text)), MAX_TAGS),
        SectionKind.WORDS: (has_query_syntax(text) or not words) + section_rows(words, MAX_WORDS),
    }
    above = list(SectionKind)[: list(SectionKind).index(section)]
    return sum(rows_of[kind] for kind in above)


def wait_out_an_all_wiki_index_build(d: Driver) -> None:
    """Wait for the All search's wiki index, if its build has begun and not yet ended.

    Built, it lists the wiki section again and logs the list: a test counting the
    lists, or the rows, lets that happen first.
    """
    if d.match_count(ALL_WIKI_INDEX_BUILDING):
        d.wait_for(ALL_WIKI_INDEX_READY, WIKI_INDEX_TIMEOUT)


def results_line(typed: str) -> str | None:
    """Return the line the app logs for `typed` in any search mode; None for one character.

    Title and tag search do nothing on a single character, and the word search
    logs on every one, so the first keystroke is the only one typed on the clock.
    """
    if len(typed) <= 1:
        return None
    return "|".join(
        pattern(marker, text=typed)
        for marker in (
            markers.SEARCH_TITLE_RESULTS,
            markers.SEARCH_TAG_RESULTS,
            markers.WORD_SEARCH_MATCHED,
            markers.ALL_SEARCH_RESULTS,
        )
    )


def box_cannot_type(d: Driver) -> str | None:
    """Return why the search box cannot take typing now, or None while it has the keyboard.

    The box's last focus line says: once it has logged losing the keyboard,
    whatever is typed goes nowhere.
    """
    last = d.last_line(_SEARCH_BOX_FOCUS_CHANGED)
    if not last:
        return "the search box has not taken the keyboard"
    if re.search(SEARCH_BOX_FOCUSED, last):
        return None
    return f"the search box has lost the keyboard: {last.strip()}"


def type_into_box(d: Driver, text: str) -> None:
    """Type into the focused search box a keystroke at a time, each after the first waited on.

    Stops with the reason as soon as the box has lost the keyboard, rather than
    waiting out a results line that will never come.
    """
    d.type_slowly(text, marker=results_line, ready=lambda: box_cannot_type(d))


def type_query(d: Driver, query: str) -> None:
    """Focus the search box from the tree node and type a query, a keystroke at a time.

    Each keystroke after the first waits on the results line it produces.
    """
    d.key_then_wait(SEARCH_BOX_FOCUSED, "Return")
    type_into_box(d, query)


def run_typed_query(d: Driver, query: str) -> None:
    """Type a query into the word box and Return to run it.

    Waits for the line the run logs, and for the keyboard to land where a run
    hands it: the first story found, else the first spelling suggested.
    """
    type_query(d, query)
    with d.expect(d.FOCUS_MOVED):
        d.key_then_wait(pattern(markers.WORD_QUERY_RUN, text=query), "Return")


def _focus_result_row(d: Driver, row: int) -> None:
    """Leave the box for the first result row and step Down to `row` (counting from 1)."""
    d.key_then_wait(d.FOCUS_MOVED, "Return")
    d.move_focus(*["Down"] * (row - 1))


def pick_title_result(d: Driver, row: int, title_enum: str) -> None:
    """Return on title-result `row` and wait for the goto to that title.

    A result picked from the keyboard hands focus to the title's read portal, so
    this also waits for that; a `wait_title_fade` after it then lets the Enter
    that opens the comic go out once the panel has faded in.
    """
    _focus_result_row(d, row)
    with (
        d.expect(pattern(markers.GOTO_TITLE, name=title_enum)),
        d.expect(d.ENTERED_AT_PORTAL),
    ):
        d.key("Return")


def open_word_balloon(d: Driver, row: int, title: str) -> None:
    """Return on the balloon of word-result `row` and wait for that story's bubbles popup.

    Returns once the popup has drawn its focus on the first bubble, so a Return
    straight after presses it.
    """
    _focus_result_row(d, row)
    d.move_focus("Right")  # the row's title -> its balloon
    with (
        d.expect(pattern(markers.SHOW_BUBBLES_FOR_SEARCH, title=title)),
        d.expect(markers.BUBBLES_POPUP_OPENED),
        d.expect(d.FOCUS_MOVED),
    ):
        d.key("Return")


def press_first_bubble(d: Driver, title: str) -> None:
    """Return on the bubble the popup opened focused on, and wait for the goto it triggers.

    The bubble press is logged some 250ms before the story's title view starts
    to fade in, so this also waits for that start: a `wait_title_fade` after it
    then waits on this fade and not on an earlier one already finished.
    """
    with (
        d.expect(pattern(markers.WORD_BUBBLE_PRESS, title=title)),
        d.expect(markers.BUBBLES_POPUP_DISMISSED),
        d.expect(d.FADE_STARTED),
    ):
        d.key("Return")
