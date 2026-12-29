"""The Ledger, Dollars and Cents: the sums of money spoken in the stories, full window.

The reader moves about it with the remote's six keys (``docs/plans/ledger.md``): Up and Down
between the chapters, Return into a chapter's sums and onto a sum's own story, Escape back
out a step at a time and at last to the bar. A tap does the same on what it lands on. A
story opened from a sum is left by Go Back, which opens the Ledger again where it was left.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.ledger import LEDGER_BOOK, ledger_chapters
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.nav_focus import logged_text

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

LEDGER_ENTERED = pattern(markers.SCREEN_ENTERED, name="ledger")
MAIN_FROM_LEDGER = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_LEDGER)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
CHAPTERS = {chapter.name: chapter for chapter in ledger_chapters()}
FORTUNE, WAGES, *_ = CHAPTERS


def _line(marker: str, **fields: object) -> str:
    """Return the pattern of a quote book's log line, as the Ledger's."""
    return pattern(marker, book=LEDGER_BOOK.log_name, **fields)


OPENED = _line(markers.QUOTE_BOOK_OPENED)
CLOSING = _line(markers.QUOTE_BOOK_CLOSING)
RESUMED = _line(markers.QUOTE_BOOK_RESUMED)


def _showing(chapter: str) -> str:
    return _line(
        markers.QUOTE_BOOK_CHAPTER_SHOWN, name=chapter, rows=str(len(CHAPTERS[chapter].rows))
    )


def _chapter_in_focus(chapter: str) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'QuoteChapterRow "{chapter}"')


def _sum_in_focus(chapter: str, index: int) -> str:
    thing = logged_text(CHAPTERS[chapter].rows[index].thing)
    return pattern(markers.NAV_FOCUS, widget=f'LedgerSumRow "{thing}"')


def _open_the_ledger_from_its_node(boot: AppBoot, ini: dict[str, str] | None = None) -> Driver:
    """Boot on Explorations, walk down to its row and press it."""
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.LEDGER)
    with (
        d.expect(markers.LEDGER_NODE_PRESSED),
        d.expect(markers.LEDGER_ACTIVE),
        d.expect(_showing(FORTUNE)),
        d.expect(_chapter_in_focus(FORTUNE)),
        d.expect(OPENED),
        d.expect(LEDGER_ENTERED),
    ):
        d.key("Return")
    return d


def test_the_ledger_opens_and_closes_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_ledger_from_its_node(boot)
    # The arrows are the page's: unlike By the Numbers, none of them leaves the screen.
    for arrow in ("Left", "Up", "Right", "Down"):
        d.key(arrow)
    d.settle()
    assert d.match_count(CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_LEDGER is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(CLOSING),
        d.expect(MAIN_FROM_LEDGER),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.LEDGER

    with d.expect(OPENED), d.expect(LEDGER_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(CLOSING),
        d.expect(MAIN_FROM_LEDGER),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(OPENED) == d.match_count(CLOSING)


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_the_chapters_are_on_the_page_under_the_bar(boot: AppBoot, layout: str) -> None:
    """They could be laid out over the top of the window, out of sight, the sums in place."""
    d = _open_the_ledger_from_its_node(boot, ini={"main_screen_layout": layout})
    d.settle()
    _, shown = taps.targets(d)
    rows = [each for each in shown if each.kind == "QuoteChapterRow" and each.whole]
    chapters = sorted(rows, key=lambda row: row.top)
    assert [each.text for each in chapters] == list(CHAPTERS), "chapters are out of sight"
    bar = taps.find(shown, text="Close")
    assert chapters[0].top >= bar.top + bar.height


def test_escape_in_the_bar_goes_back_to_the_ledger(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_ledger_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_LEDGER), d.expect(MAIN_ENTERED):
        d.key("Return")


def test_a_story_is_opened_from_its_sum_and_go_back_returns_to_it(boot: AppBoot) -> None:
    """Return goes into the sums and on one opens its story; back is the same row."""
    row = CHAPTERS[WAGES].rows[2]
    d = _open_the_ledger_from_its_node(boot)
    with d.expect(_showing(WAGES)), d.expect(_chapter_in_focus(WAGES)):
        d.key("Down")
    with (
        d.expect(_line(markers.QUOTE_BOOK_ROWS_ENTERED, name=WAGES)),
        d.expect(_sum_in_focus(WAGES, 0)),
    ):
        d.key("Return")
    d.key_then_wait(_sum_in_focus(WAGES, 1), "Down")
    d.key_then_wait(_sum_in_focus(WAGES, 2), "Down")

    with (
        d.expect(_line(markers.QUOTE_BOOK_STORY_OPENING, title=row.title.name, name=WAGES)),
        d.expect(CLOSING),
        d.expect(MAIN_FROM_LEDGER),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=row.title.name, previous=nodes.LEDGER)),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=row.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.LEDGER)),
        d.expect(_showing(WAGES)),
        d.expect(_sum_in_focus(WAGES, 2)),
        d.expect(_line(markers.QUOTE_BOOK_RESUMED, row="3", name=WAGES)),
        d.expect(LEDGER_ENTERED),
    ):
        d.go_back()

    # The keys are where they were: Up is the row above, and Escape goes out a step at a time.
    d.key_then_wait(_sum_in_focus(WAGES, 1), "Up")
    with (
        d.expect(_line(markers.QUOTE_BOOK_ROWS_LEFT, name=WAGES)),
        d.expect(_chapter_in_focus(WAGES)),
    ):
        d.key("Escape")
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_LEDGER), d.expect(MAIN_ENTERED):
        d.key("Return")
    # Closed by the bar, it opens on its first chapter.
    with d.expect(_showing(FORTUNE)), d.expect(LEDGER_ENTERED):
        d.key("Return")
    assert d.match_count(RESUMED) == 1


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_the_sums_are_under_the_chapters_on_one_page_and_beside_them_on_the_spread(
    boot: AppBoot, layout: str
) -> None:
    """Where the app says a tap reaches the chapters and the sums of the one shown."""
    d = _open_the_ledger_from_its_node(boot, ini={"main_screen_layout": layout})
    d.settle()
    (width, _), shown = taps.targets(d)
    chapters = [each for each in shown if each.kind == "QuoteChapterRow"]
    sums = [each for each in shown if each.kind == "LedgerSumRow"]
    assert len(chapters) == len(CHAPTERS)
    assert len(sums) > 1

    foot_of_the_chapters = max(each.top + each.height for each in chapters)
    right_of_the_chapters = max(each.left + each.width for each in chapters)
    if layout == TWO_PAGE_SPREAD:
        assert right_of_the_chapters <= width / 2 <= min(each.left for each in sums)
        assert min(each.top for each in sums) < foot_of_the_chapters
    else:
        assert min(each.top for each in sums) >= foot_of_the_chapters
        assert min(each.left for each in sums) < right_of_the_chapters

    # The keys go the same way in both: into the sums by Return, and out by Escape. On the
    # spread a picture from the sum's story is behind the chapters; one page has none.
    first = CHAPTERS[FORTUNE].rows[0]
    if layout == TWO_PAGE_SPREAD:
        with (
            d.expect(_sum_in_focus(FORTUNE, 0)),
            d.expect(
                _line(markers.QUOTE_BOOK_WALLPAPER_PICKED, name=first.story, title=first.title.name)
            ),
            d.expect(_line(markers.QUOTE_BOOK_WALLPAPER_UP, name=first.story)),
        ):
            d.key("Return")
    else:
        d.key_then_wait(_sum_in_focus(FORTUNE, 0), "Return")
        assert d.match_count(_line(markers.QUOTE_BOOK_WALLPAPER_PICKED)) == 0
    d.key_then_wait(_chapter_in_focus(FORTUNE), "Escape")


def test_taps_show_a_chapter_and_open_a_story_at_its_page(boot: AppBoot) -> None:
    """A tap on a chapter, on Back and on a sum. The keys were never on the sum's row."""
    row = CHAPTERS[WAGES].rows[1]
    d = _open_the_ledger_from_its_node(boot)
    taps.tap(d, text="Back")  # greyed: nothing to go back out of
    with d.expect(_showing(WAGES)), d.expect(_chapter_in_focus(WAGES)):
        taps.tap(d, kind="QuoteChapterRow", text=WAGES)
    d.key_then_wait(_sum_in_focus(WAGES, 0), "Return")
    taps.tap_then_wait(d, _line(markers.QUOTE_BOOK_ROWS_LEFT, name=WAGES), text="Back")
    assert d.match_count(_line(markers.QUOTE_BOOK_ROWS_LEFT)) == 1
    d.settle()

    with (
        d.expect(_line(markers.QUOTE_BOOK_STORY_OPENING, title=row.title.name, name=WAGES)),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=row.title.name, previous=nodes.LEDGER)),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=row.page)),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="LedgerSumRow", text=row.thing)
    # A tap leaves the keys with the tree, so Go Back needs no Escape first. The ring is on
    # the sum, though the keys never were: it is how the reader finds it again.
    with (
        d.expect(_line(markers.QUOTE_BOOK_RESUMED, row="2", name=WAGES)),
        d.expect(_sum_in_focus(WAGES, 1)),
        d.expect(LEDGER_ENTERED),
    ):
        d.go_back()
