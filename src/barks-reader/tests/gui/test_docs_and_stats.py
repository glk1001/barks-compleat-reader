"""The statistics screen, the documents and the articles.

The documents include the illustrated history's chapters; the articles open in the comic
reader.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, nodes
from barks_gui.logs import fields_of, last_field
from barks_gui.steps import DOCUMENT_ENTERED, MAIN_FROM_DOCUMENT, open_document
from barks_reader.core import log_markers as markers
from barks_reader.core.circulation_statistics import CIRCULATION_ITEMS
from barks_reader.core.display_unit import build_document_units
from barks_reader.core.document_chapters import list_document_pages
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import MainLayoutMode
from barks_reader.core.speech_statistics import CLOUD_ITEMS, SPEECH_ITEMS
from barks_reader.core.statistics_series import (
    CHARACTER_ITEMS,
    CHART_ITEMS,
    PAGE_CHART_SUFFIX,
    PAY_ITEMS,
    items_in,
    page_chart_file,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from barks_gui.harness import AppBoot
    from barks_reader.core.document_chapters import DocumentChapter
    from barks_reader.core.document_links import StoryLink
    from gui_driver import Driver

LOADING_IMAGE = pattern(markers.STATISTICS_LOADING_IMAGE)


def _every_image(folder: Path) -> tuple[list[str], list[str], list[str], list[str]]:
    """Return the images the menu has for `folder`, in its order: wide files.

    Those before the Speech list are in two: the tabs' own charts, and the rows of the
    Pay, the Characters and the Circulation lists.
    """
    lists = ((*PAY_ITEMS, *CHARACTER_ITEMS, *CIRCULATION_ITEMS), SPEECH_ITEMS, CLOUD_ITEMS)
    charts = [filename for _label, filename in CHART_ITEMS]
    early_lists, speech, clouds = (
        [filename for _label, filename in items_in(folder, items)] for items in lists
    )
    return charts, early_lists, speech, clouds


def _step_on(d: Driver) -> None:
    """Press Right on the tabs, and wait for the step on and for its image."""
    with d.expect(pattern(markers.STATISTICS_STEPPED, way=markers.STATISTICS_STEP_ON)):
        d.key_then_wait(LOADING_IMAGE, "Right")


def _step_back(d: Driver) -> None:
    """Press Left on the tabs, and wait for the step back and for its image."""
    with d.expect(pattern(markers.STATISTICS_STEPPED, way=markers.STATISTICS_STEP_BACK)):
        d.key_then_wait(LOADING_IMAGE, "Left")


def test_right_and_left_step_through_every_image_and_return_opens_a_list(boot: AppBoot) -> None:
    """Right and Left show the image after and before; Return on a list's tab opens it.

    The order is the tabs' charts and then each list's rows (Pay, Characters,
    Circulation, Speech, Word Clouds), round at its ends. A list the
    keys open has its ring on the row on show.
    """
    d = boot(nodes.STATISTICS)
    d.key_then_wait(markers.STATISTICS_ENTERED_NAV, "Right")
    folder = Path(fields_of(d, markers.STATISTICS_LOADING_IMAGE, "path")[0]).parent
    charts, early_lists, speech, clouds = _every_image(folder)
    assert len(speech) > 1, "the Speech list needs a second row to move the ring to"
    assert len(clouds) > 1, "the Word Clouds list needs a row above its last"

    _step_on(d)  # the second chart
    _step_back(d)  # back to the first
    _step_back(d)  # round to the last cloud, the ring on Word Clouds
    d.key_then_wait(markers.STATISTICS_ENTERED_DROPDOWN, "Return")
    d.move_focus("Up")  # from the row on show, the last, to the one above
    _pick_the_focused_row(d)
    _step_on(d)  # the keys are back on the tabs: the last cloud again
    _step_on(d)  # round to the first chart
    for _image in (*charts[1:], *early_lists, speech[0]):
        _step_on(d)  # on through the charts and the first lists' rows to Speech's first
    d.key_then_wait(markers.STATISTICS_ENTERED_DROPDOWN, "Return")
    d.move_focus("Down")  # from the row on show, the first, to the second
    _pick_the_focused_row(d)
    d.key_then_wait(markers.STATISTICS_EXITED_NAV, "Escape")

    # Each load named a real file, in the order of the menu.
    loaded = [Path(p) for p in fields_of(d, markers.STATISTICS_LOADING_IMAGE, "path")]
    assert all(p.is_file() for p in loaded), loaded
    # An image is drawn twice; which is shown goes by the layout the app booted in.
    on_the_spread = last_field(d, markers.MAIN_LAYOUT_MODE, "mode") == MainLayoutMode.SPREAD.value
    for image in loaded:
        assert image.stem.endswith(PAGE_CHART_SUFFIX) == on_the_spread, image
    in_shape = page_chart_file if on_the_spread else str
    assert [image.name for image in loaded] == [
        in_shape(filename)
        for filename in (
            charts[0],  # at boot
            charts[1],
            charts[0],
            clouds[-1],
            clouds[-2],  # picked from the list
            clouds[-1],
            *charts,
            *early_lists,
            speech[0],
            speech[1],  # picked from the list
        )
    ]
    # Every step said which image it went to, and which way.
    stepped = list(
        zip(
            fields_of(d, markers.STATISTICS_STEPPED, "way"),
            fields_of(d, markers.STATISTICS_STEPPED, "name"),
            strict=True,
        )
    )
    on, back = markers.STATISTICS_STEP_ON, markers.STATISTICS_STEP_BACK
    assert stepped == [
        (on, charts[1]),
        (back, charts[0]),
        (back, clouds[-1]),
        (on, clouds[-1]),
        *((on, filename) for filename in (*charts, *early_lists, speech[0])),
    ]


def _pick_the_focused_row(d: Driver) -> None:
    """Press Return on a list's focused row, and wait for its image and the list to close."""
    # The dropdown still eats keys until it has dismissed itself, so wait for that too.
    with (
        d.expect(markers.STATISTICS_EXITED_DROPDOWN),
        d.expect(LOADING_IMAGE),
        d.expect(d.DROPDOWN_DISMISSED),
    ):
        d.key("Return")


def test_on_the_spread_a_chart_is_its_page_shaped_drawing(boot: AppBoot) -> None:
    """On the two-page spread the right-hand page shows a chart drawn in a page's shape."""
    d = boot(nodes.STATISTICS, ini={"main_screen_layout": "Two-page spread"})
    d.key_then_wait(markers.STATISTICS_ENTERED_NAV, "Right")
    _step_on(d)  # the second tab's chart
    d.key_then_wait(markers.STATISTICS_EXITED_NAV, "Escape")

    # The first tab's chart at boot, loaded once and in the page's shape, then the second's.
    loaded = [Path(p) for p in fields_of(d, markers.STATISTICS_LOADING_IMAGE, "path")]
    assert [p.name for p in loaded] == [
        page_chart_file(CHART_ITEMS[0][1]),
        page_chart_file(CHART_ITEMS[1][1]),
    ]
    assert all(p.is_file() for p in loaded), loaded


PAGES_FOR_A_TURN = 2
ARTICLE_OPENING_PAGE = 0  # an article has no cue: it opens at its front page


def test_an_article_opens_in_the_comic_reader(boot: AppBoot) -> None:
    """Introduction articles are comics: Return on the node opens the reader."""
    d = boot(nodes.INTRODUCTION)
    d.select_node(nodes.FANTA_INTRO_ARTICLE)
    with (
        d.expect(pattern(markers.ARTICLE_NODE_PRESSED)),
        d.expect(pattern(markers.ALL_IMAGES_LOADED), 30),
    ):
        d.key("Return")
    # The node pressed is the article selected (logged by its Titles name), and
    # an article has no cue, so it opens at its front page.
    assert d.current_node() == nodes.FANTA_INTRO_ARTICLE
    assert re.fullmatch(r"[A-Z0-9_]+", last_field(d, markers.ARTICLE_NODE_PRESSED, "name"))
    assert d.current_page() == ARTICLE_OPENING_PAGE
    d.close_reader()


MAIN_FROM_NUMBERS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_BY_THE_NUMBERS)
NUMBERS_ENTERED = pattern(markers.SCREEN_ENTERED, name="corpus_stats")
# The canned history finished The Ghost of the Grotto once, and nothing else.
CANNED_STORIES_READ = 1
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _close_document(d: Driver) -> None:
    """Escape opens the document reader's menu on Close; Return presses it."""
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.DOCUMENT_CLOSING), d.expect(MAIN_FROM_DOCUMENT):
        d.key("Return")


def _pages_opened(d: Driver, title: str) -> int:
    """Return the page count `title` opened with, after checking every page shown agreed."""
    assert last_field(d, markers.DOCUMENT_OPENED, "title") == title
    pages = int(last_field(d, markers.DOCUMENT_OPENED, "pages"))
    assert pages >= 1
    assert set(fields_of(d, markers.DOCUMENT_PAGE, "pages")) == {str(pages)}
    return pages


def test_the_intro_document_opens_and_closes(boot: AppBoot) -> None:
    d = boot(nodes.INTRODUCTION)
    open_document(d, nodes.INTRO_DOCUMENT)
    pages = _pages_opened(d, nodes.INTRO_DOCUMENT)
    assert pages == expected.document_page_count(expected.intro_document_dir())
    assert fields_of(d, markers.DOCUMENT_PAGE, "page") == ["1"]
    _close_document(d)


def test_the_how_to_opens_from_its_node_a_page_at_a_time_and_closes_onto_it(
    boot: AppBoot,
) -> None:
    """The node under Introduction opens the document the dots menu opens, the same way."""
    d = boot(nodes.INTRODUCTION)
    with d.expect(pattern(markers.DOCUMENT_ONE_PAGE_AT_A_TIME)):
        open_document(d, nodes.HOW_TO_DOCUMENT)
    pages = _pages_opened(d, nodes.HOW_TO_DOCUMENT)
    assert pages == expected.document_page_count(expected.how_to_document_dir())
    # Every page, as they are numbered: the tenth is after the ninth, not after the first.
    for page in range(2, pages + 1):
        d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=page), "Right")
    assert fields_of(d, markers.DOCUMENT_PAGE, "filename") == [
        f"page-{page}.jpg" for page in range(1, pages + 1)
    ]
    assert fields_of(d, markers.DOCUMENT_RIGHT_PAGE, "page") == []
    _close_document(d)
    assert d.current_node() == nodes.HOW_TO_DOCUMENT


def test_the_essay_on_censorship_opens_from_its_node_and_closes_onto_it(boot: AppBoot) -> None:
    """Its two pages are one pair on the two-page spread, and a turn on the single page."""
    doc_dir = expected.why_uncensored_document_dir()
    if not doc_dir.is_dir():
        pytest.skip("the essay's pages are not in this data pack")
    d = boot(nodes.APPENDIX)
    open_document(d, nodes.WHY_UNCENSORED_DOCUMENT)
    if last_field(d, markers.MAIN_LAYOUT_MODE, "mode") == MainLayoutMode.SPREAD.value:
        assert fields_of(d, markers.DOCUMENT_RIGHT_PAGE, "page") == ["2"]
    else:
        d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=2), "Right")
    pages = _pages_opened(d, nodes.WHY_UNCENSORED_DOCUMENT)
    assert pages == expected.document_page_count(doc_dir)
    _close_document(d)
    assert d.current_node() == nodes.WHY_UNCENSORED_DOCUMENT


def test_the_censorship_document_turns_pages(boot: AppBoot) -> None:
    """Right turns a page, or on the two-page spread a pair (pages 1 and 2, then 3 and 4)."""
    d = boot(nodes.APPENDIX)
    open_document(d, nodes.CENSORSHIP_DOCUMENT)
    paired = last_field(d, markers.MAIN_LAYOUT_MODE, "mode") == MainLayoutMode.SPREAD.value
    turned_to = 3 if paired else 2
    d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=turned_to), "Right")
    d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=1), "Left")
    pages = _pages_opened(d, nodes.CENSORSHIP_DOCUMENT)
    assert pages == expected.document_page_count(expected.censorship_document_dir())
    assert pages >= PAGES_FOR_A_TURN + (1 if paired else 0)
    assert fields_of(d, markers.DOCUMENT_PAGE, "page") == ["1", str(turned_to), "1"]
    if paired:
        assert fields_of(d, markers.DOCUMENT_RIGHT_PAGE, "page") == ["2", "4", "2"]
    _close_document(d)


def test_by_the_numbers_opens_and_closes_two_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does Left."""
    d = boot(nodes.INTRODUCTION)
    d.select_node(nodes.BY_THE_NUMBERS)
    with (
        d.expect(markers.BY_THE_NUMBERS_ACTIVE),
        d.expect(markers.CORPUS_STATS_OPENED),
        d.expect(NUMBERS_ENTERED),
        # 'You have read': the canned history finished one story, in a read of a minute.
        d.expect(pattern(markers.CORPUS_STATS_STORIES_READ, read=CANNED_STORIES_READ)),
    ):
        d.key("Return")
    # MAIN_FROM_NUMBERS is logged as the transition starts; the main screen's
    # entered line, once it ends. That line is already in the log from boot, so
    # only a NEW one counts - the plain wait_for would return at once.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.CORPUS_STATS_CLOSING),
        d.expect(MAIN_FROM_NUMBERS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    with d.expect(markers.CORPUS_STATS_OPENED), d.expect(NUMBERS_ENTERED):
        d.key("Return")  # the node is still selected
    with d.expect(markers.CORPUS_STATS_CLOSING), d.expect(MAIN_FROM_NUMBERS):
        d.key("Left")


# --- the illustrated history: chapters, and their figures' stories -----------------------
#
# The chapters move as the history grows, so every name, page and story here is read from
# the data (`expected.illustrated_history_chapters`, `expected.first_linked_page`), and a
# machine without them skips.

GOTO_STORY = pattern(markers.DOCUMENT_GOTO_STORY)


def _linked_page(d: Driver, *, several: bool) -> expected.LinkedPage:
    """Return the first chapter page with one story link (or several), else skip.

    As the booted app shows pages: on the two-page spread in pairs from the first,
    with Go to Story offering both pages' links, so the page is the pair's first.
    """
    if not expected.illustrated_history_chapters():
        pytest.skip(f"no illustrated-history chapters here: {expected.illustrated_history_dir()}")
    paired = last_field(d, markers.MAIN_LAYOUT_MODE, "mode") == MainLayoutMode.SPREAD.value
    linked = expected.first_linked_page(several=several, paired=paired)
    if linked is None:
        pytest.skip(f"no chapter page links {'several stories' if several else 'one story'}")
    return linked


def _open_chapter_at(d: Driver, linked: expected.LinkedPage) -> None:
    """Open the history, then the page's chapter, and turn to the page."""
    d.open_branch(nodes.ILLUSTRATED_HISTORY)
    open_document(d, linked.chapter.title)
    for page in linked.turns:
        d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=page), "Right")


def _focus_go_to_story(d: Driver) -> None:
    """Escape opens the bar on Close, its default; Go to Story is the button before it."""
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.move_focus("Left")


def _went_to(d: Driver, link: StoryLink) -> None:
    """Check the jump named `link`'s story and page, and selected the story."""
    assert last_field(d, markers.DOCUMENT_GOTO_STORY, "name") == link.title.name
    assert last_field(d, markers.DOCUMENT_GOTO_STORY, "page") == link.page
    assert d.current_node() == link.title.name


def test_the_history_node_lists_the_chapters_on_disk(boot: AppBoot) -> None:
    """Under Introduction, the history's children are its chapter folders, in order."""
    chapters = expected.illustrated_history_chapters()
    if not chapters:
        pytest.skip(f"no illustrated-history chapters here: {expected.illustrated_history_dir()}")
    d = boot(nodes.INTRODUCTION)
    d.open_branch(nodes.ILLUSTRATED_HISTORY)
    for chapter in chapters:
        d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=chapter.title), "Down")
    # Nothing follows them: the next node down is the Introduction's next one.
    d.key_then_wait(pattern(markers.NEW_SELECTED_NODE, name=nodes.BY_THE_NUMBERS), "Down")


def test_go_to_story_then_go_back_returns_to_the_page(boot: AppBoot) -> None:
    """A page's one story is gone to at once; Go Back reopens the chapter at that page."""
    d = boot(nodes.INTRODUCTION)
    linked = _linked_page(d, several=False)
    (link,) = linked.links
    _open_chapter_at(d, linked)
    _focus_go_to_story(d)
    with (
        d.expect(GOTO_STORY),
        d.expect(markers.DOCUMENT_CLOSING),
        d.expect(MAIN_FROM_DOCUMENT),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=link.page)),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=link.title.name)),
    ):
        d.key("Return")
    _went_to(d, link)

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    # Back closes the story's branch and puts the tree at the chapter's node, as a fresh
    # open leaves it, so closing the chapter lands there and not on the story.
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=linked.chapter.title)),
        d.expect(pattern(markers.NODE_COLLAPSED_NO_STATE_CHANGE, name="The Stories")),
        d.expect(pattern(markers.DOCUMENT_OPENED, title=linked.chapter.title)),
        d.expect(pattern(markers.DOCUMENT_PAGE, page=linked.page)),
        d.expect(DOCUMENT_ENTERED),
    ):
        d.go_back()
    assert fields_of(d, markers.DOCUMENT_PAGE, "page")[-1] == str(linked.page)

    # The bar comes back on Close: each document opens with it the default, not with
    # the button pressed last in the one before (here Go to Story).
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.DOCUMENT_CLOSING), d.expect(MAIN_FROM_DOCUMENT):
        d.key("Return")


def _page_turns(chapter: DocumentChapter, *, paired: bool) -> list[int]:
    """Return the page each Right logs on the way from a chapter's first page to its last."""
    count = len(list_document_pages(chapter.doc_dir))
    if not paired:
        return list(range(2, count + 1))
    units, _ = build_document_units(count)
    return [unit.left_page_index + 1 for unit in units[1:]]


@contextmanager
def _turns_to(d: Driver, chapter: DocumentChapter, *, page: int) -> Generator[None]:
    """Expect the key pressed inside to open `chapter` at `page`, the tree following."""
    with (
        d.expect(pattern(markers.DOCUMENT_CHAPTER_TURNED, title=chapter.title)),
        d.expect(pattern(markers.DOCUMENT_PAGE, page=page)),
        d.expect(pattern(markers.DOCUMENT_CHAPTER_NODE_SELECTED, name=chapter.title)),
    ):
        yield


def test_the_chapters_read_on_from_one_to_the_next(boot: AppBoot) -> None:
    """Right past a chapter's last page opens the next; Left from its first, the one before.

    The tree follows, so closing the reader lands on the chapter read to.
    """
    chapters = expected.illustrated_history_chapters()
    if len(chapters) < CHAPTERS_FOR_A_TURN:
        pytest.skip(f"fewer than two history chapters here: {expected.illustrated_history_dir()}")
    first, second = chapters[0], chapters[1]
    d = boot(nodes.INTRODUCTION)
    paired = last_field(d, markers.MAIN_LAYOUT_MODE, "mode") == MainLayoutMode.SPREAD.value
    turns = _page_turns(first, paired=paired)
    d.open_branch(nodes.ILLUSTRATED_HISTORY)
    open_document(d, first.title)
    for page in turns:
        d.key_then_wait(pattern(markers.DOCUMENT_PAGE, page=page), "Right")

    with _turns_to(d, second, page=1):
        d.key("Right")
    # Back into the first chapter at its last page.
    with _turns_to(d, first, page=turns[-1] if turns else 1):
        d.key("Left")
    with _turns_to(d, second, page=1):
        d.key("Right")

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.DOCUMENT_CLOSING), d.expect(MAIN_FROM_DOCUMENT):
        d.key("Return")
    assert d.current_node() == second.title


CHAPTERS_FOR_A_TURN = 2


def test_several_stories_on_a_page_are_picked_from_a_list(boot: AppBoot) -> None:
    """Go to Story on a page with several stories lists them; Down then Return picks the second."""
    d = boot(nodes.INTRODUCTION)
    linked = _linked_page(d, several=True)
    second = linked.links[1]
    _open_chapter_at(d, linked)
    _focus_go_to_story(d)
    d.key_then_wait(d.FOCUS_MOVED, "Return")  # the list opens, its first story focused
    d.move_focus("Down")
    with (
        d.expect(GOTO_STORY),
        d.expect(d.DROPDOWN_DISMISSED),
        d.expect(MAIN_FROM_DOCUMENT),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=second.title.name)),
    ):
        d.key("Return")
    _went_to(d, second)
