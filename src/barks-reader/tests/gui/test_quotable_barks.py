"""Quotable Barks: the best lines of the stories, full window.

It is a quote book as *Dollars and Cents* is, and ``test_the_ledger.py`` tests what the two
share. Here is what is its own: its row and its way in and out, its chapters, and a story
opened from a quote by the keys and by a tap.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import memory, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.nav_focus import logged_text
from barks_reader.core.quotable_barks import QUOTABLE_BARKS_BOOK, quotable_chapters

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

QUOTES_ENTERED = pattern(markers.SCREEN_ENTERED, name="quotes")
MAIN_FROM_QUOTES = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_QUOTES)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
CHAPTERS = {chapter.name: chapter for chapter in quotable_chapters()}
MONEY, WORK, *_, NARRATOR = CHAPTERS


def _line(marker: str, **fields: object) -> str:
    """Return the pattern of a quote book's log line, as Quotable Barks'."""
    return pattern(marker, book=QUOTABLE_BARKS_BOOK.log_name, **fields)


OPENED = _line(markers.QUOTE_BOOK_OPENED)
CLOSING = _line(markers.QUOTE_BOOK_CLOSING)


def _showing(chapter: str) -> str:
    return _line(
        markers.QUOTE_BOOK_CHAPTER_SHOWN, name=chapter, rows=str(len(CHAPTERS[chapter].rows))
    )


def _chapter_in_focus(chapter: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'QuoteChapterRow "{chapter}"')


def _quote_in_focus(chapter: str, index: int) -> str:
    words = logged_text(CHAPTERS[chapter].rows[index].text)
    return pattern(markers.NAV_FOCUS, widget=f'QuotableBarksRow "{words}"')


def _quotes_shown(d: Driver) -> dict[str, tuple[int, int]]:
    """Return the quotes in view, from the top, each with its top edge and its height."""
    _, shown = taps.targets(d)
    quotes = [each for each in shown if each.kind == "QuotableBarksRow"]
    return {each.text: (each.top, each.height) for each in sorted(quotes, key=lambda q: q.top)}


def _open_the_quotes_from_their_node(boot: AppBoot, ini: dict[str, str] | None = None) -> Driver:
    """Boot on Explorations, walk down to the row and press it."""
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.QUOTES)
    with (
        d.expect(markers.QUOTES_NODE_PRESSED),
        d.expect(markers.QUOTES_ACTIVE),
        d.expect(_showing(MONEY)),
        d.expect(_chapter_in_focus(MONEY)),
        d.expect(OPENED),
        d.expect(QUOTES_ENTERED),
    ):
        d.key("Return")
    return d


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_every_chapter_is_shown_and_the_bar_closes_it(boot: AppBoot, layout: str) -> None:
    """Down goes through all eleven; the quotes are in reach under the last one on one page."""
    d = _open_the_quotes_from_their_node(boot, ini={"main_screen_layout": layout})
    for chapter in list(CHAPTERS)[1:]:
        d.key_then_wait(_showing(chapter), "Down")
    d.settle()
    _, shown = taps.targets(d)
    assert len([each for each in shown if each.kind == "QuoteChapterRow"]) == len(CHAPTERS)
    assert len([each for each in shown if each.kind == "QuotableBarksRow"]) > 1

    d.key_then_wait(_quote_in_focus(NARRATOR, 0), "Return")
    d.key_then_wait(_chapter_in_focus(NARRATOR), "Escape")
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_QUOTES), d.expect(MAIN_ENTERED):
        d.key("Return")
    assert d.current_node() == nodes.QUOTES


def test_a_story_is_opened_from_its_quote_and_go_back_returns_to_it(boot: AppBoot) -> None:
    """By the keys: the story at the quote's page, and back onto the same quote."""
    row = CHAPTERS[WORK].rows[1]
    d = _open_the_quotes_from_their_node(boot)
    d.key_then_wait(_chapter_in_focus(WORK), "Down")
    d.key_then_wait(_quote_in_focus(WORK, 0), "Return")
    d.key_then_wait(_quote_in_focus(WORK, 1), "Down")
    with (
        d.expect(_line(markers.QUOTE_BOOK_STORY_OPENING, title=row.title.name, name=WORK)),
        d.expect(CLOSING),
        d.expect(MAIN_FROM_QUOTES),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=row.title.name, previous=nodes.QUOTES)),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=row.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.QUOTES)),
        d.expect(_showing(WORK)),
        d.expect(_quote_in_focus(WORK, 1)),
        d.expect(_line(markers.QUOTE_BOOK_RESUMED, row="2", name=WORK)),
        d.expect(QUOTES_ENTERED),
    ):
        d.go_back()


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_go_back_to_a_tapped_quote_far_down_shows_it_where_it_was(
    boot: AppBoot, layout: str
) -> None:
    """A tap opens the story; back is the same quote with the ring, and the list unmoved."""
    far = 30
    row = CHAPTERS[WORK].rows[far]
    d = _open_the_quotes_from_their_node(boot, ini={"main_screen_layout": layout})
    with d.expect(_showing(WORK)), d.expect(_chapter_in_focus(WORK)):
        taps.tap(d, kind="QuoteChapterRow", text=WORK)
    d.key_then_wait(_quote_in_focus(WORK, 0), "Return")
    # Past it and up again, so that it is not at the foot of the view.
    for index in range(1, far + 3):
        d.key_then_wait(_quote_in_focus(WORK, index), "Down")
    for index in (far + 1, far):
        d.key_then_wait(_quote_in_focus(WORK, index), "Up")
    d.settle()
    before = _quotes_shown(d)
    assert row.text in before
    assert list(before)[-1] != row.text
    with (
        d.expect(_line(markers.QUOTE_BOOK_STORY_OPENING, title=row.title.name, name=WORK)),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=row.title.name, previous=nodes.QUOTES)),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=row.page)),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="QuotableBarksRow", text=row.text)
    with (
        d.expect(_line(markers.QUOTE_BOOK_RESUMED, row=str(far + 1), name=WORK)),
        d.expect(_quote_in_focus(WORK, far)),
        d.expect(QUOTES_ENTERED),
    ):
        d.go_back()
    d.settle()
    assert _quotes_shown(d) == before


def test_round_trips_to_the_quotes_and_a_story_leave_nothing_behind(boot: AppBoot) -> None:
    """Into a chapter, to a quote's story, back to the quote, and out: again and again."""
    row = CHAPTERS[WORK].rows[1]
    d = _open_the_quotes_from_their_node(boot, ini={"main_screen_layout": TWO_PAGE_SPREAD})

    def to_the_story_and_out() -> None:
        d.key_then_wait(_chapter_in_focus(WORK), "Down")
        d.key_then_wait(_quote_in_focus(WORK, 0), "Return")
        d.key_then_wait(_quote_in_focus(WORK, 1), "Down")
        d.settle()
        with (
            d.expect(pattern(markers.NEW_SELECTED_NODE, name=row.title.name)),
            d.expect(CLOSING),
            d.expect(MAIN_ENTERED),
        ):
            d.key("Return")
        d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
        with d.expect(_quote_in_focus(WORK, 1)), d.expect(QUOTES_ENTERED):
            d.go_back()
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_chapter_in_focus(MONEY)), d.expect(QUOTES_ENTERED):
            d.key("Return")
        to_the_story_and_out()

    to_the_story_and_out()
    memory.assert_round_trips_leave_nothing(d, round_trip)
