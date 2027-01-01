"""The wall of signs and headlines: what Barks lettered in a scene, a full-window screen.

It is the sound effects' screen with another wall on it, so `test_the_sound_effects.py` has
the tests of how a wall works. These are of what is this one's own: its row in the tree, its
tiles by the year of the story and by kind, and the story each opens.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, memory, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD
from barks_reader.core.nav_focus import logged_text
from barks_reader.core.sign_wall import BY_KIND, BY_YEAR, SIGNS_WALL

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.sign_wall import SignTile
    from barks_reader.core.wall import WallOrder
    from gui_driver import Driver

WALL = SIGNS_WALL.log_name
OPENED = pattern(markers.WALL_OPENED, wall=WALL)
CLOSING = pattern(markers.WALL_CLOSING, wall=WALL)
SIGNS_ENTERED = pattern(markers.SCREEN_ENTERED, name="signs")
MAIN_FROM_SIGNS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SIGNS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _in_focus(tile: SignTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'WallTileButton "{logged_text(tile.name)}"')


def _panel_up(tile: SignTile) -> str:
    """Return the line of its panel, which the words and their buttons come with."""
    return pattern(markers.WALL_PANEL_UP, wall=WALL, name=tile.name)


def _in_the_order(order: WallOrder[SignTile]) -> str:
    return pattern(markers.WALL_ORDER_CHANGED, wall=WALL, order=order.text)


def _open_the_signs_from_their_node(boot: AppBoot, ini: dict[str, str] | None = None) -> Driver:
    """Boot on Explorations, walk down to their row and press it."""
    tiles = expected.signs()
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.SIGNS)
    with (
        d.expect(markers.SIGNS_NODE_PRESSED),
        d.expect(markers.SIGNS_ACTIVE),
        d.expect(OPENED),
        d.expect(SIGNS_ENTERED),
        d.expect(_in_focus(tiles[0])),
        d.expect(pattern(markers.WALL_UP, wall=WALL, tiles=str(len(tiles)))),
    ):
        d.key("Return")
    return d


def test_the_signs_open_and_close(boot: AppBoot) -> None:
    """Escape is on Close and Return closes, and so does a tap."""
    d = _open_the_signs_from_their_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_SIGNS), d.expect(MAIN_ENTERED):
        d.key("Return")
    assert d.current_node() == nodes.SIGNS

    with d.expect(OPENED), d.expect(SIGNS_ENTERED):
        d.key("Return")  # the node is still selected
    with d.expect(CLOSING), d.expect(MAIN_FROM_SIGNS), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")


def test_the_bar_puts_the_signs_by_kind_and_back(boot: AppBoot) -> None:
    """Left of Close, by the remote; and back to the order of their years by a tap."""
    by_year = expected.signs()
    by_kind = BY_KIND.arrange(by_year)
    d = _open_the_signs_from_their_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    with d.expect(_in_the_order(BY_KIND)), d.expect(_in_focus(by_kind[0])):
        d.key("Return")
    d.key_then_wait(_in_focus(by_kind[1]), "Right")

    with d.expect(_in_the_order(BY_YEAR)), d.expect(_in_focus(by_year[0])):
        taps.tap(d, text=BY_YEAR.text)


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_story_is_opened_from_its_sign_and_go_back_returns_there(
    boot: AppBoot, layout: str
) -> None:
    """Return opens the story at the sign's page; back is the same tile."""
    first, second, tile = expected.signs()[:3]
    assert tile.page is not None
    d = _open_the_signs_from_their_node(boot, {"main_screen_layout": layout})
    d.key_then_wait(_in_focus(second), "Right")
    d.key_then_wait(_in_focus(tile), "Right")
    with (
        d.expect(
            pattern(
                markers.WALL_STORY_OPENING,
                wall=WALL,
                title=tile.title.name,
                page=tile.page,
                name=tile.name,
            )
        ),
        d.expect(CLOSING),
        d.expect(MAIN_FROM_SIGNS),
        d.expect(pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SIGNS)),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=tile.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.SIGNS)),
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.name)),
        d.expect(_in_focus(tile)),
        d.expect(SIGNS_ENTERED),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(first)), d.expect(SIGNS_ENTERED):
        d.key("Return")


def test_a_one_pager_is_read_from_its_sign_among_the_others(boot: AppBoot) -> None:
    """It has no page of its own to open at: it is a page of all the one-pagers."""
    by_kind = BY_KIND.arrange(expected.signs())
    index, tile = next((i, t) for i, t in enumerate(by_kind) if t.page is None)
    d = _open_the_signs_from_their_node(boot, {"main_screen_layout": SINGLE_PAGE})
    with d.expect(_in_the_order(BY_KIND)), d.expect(_in_focus(by_kind[0])):
        taps.tap(d, text=BY_KIND.text)
    with d.expect(_panel_up(tile)):
        for step in by_kind[1 : index + 1]:
            d.key_then_wait(_in_focus(step), "Right")
    with d.expect(d.ALL_IMAGES_LOADED, timeout=30):
        taps.tap(d, text="Read this page")
    assert d.current_page() > 0
    with d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.name)):
        d.close_reader()


def test_round_trips_to_the_signs_and_a_story_leave_nothing_behind(boot: AppBoot) -> None:
    """By kind, to a story, back to the wall, and out: again and again.

    The sound effects' own such test scrolls the wall, on the spread, and the characters'
    goes out to a list. This one goes out to a story and comes back, on one page.
    """
    by_year = expected.signs()
    tile = BY_KIND.arrange(by_year)[1]
    d = _open_the_signs_from_their_node(boot, {"main_screen_layout": SINGLE_PAGE})

    def to_the_story_and_out() -> None:
        with d.expect(_in_the_order(BY_KIND)):
            taps.tap(d, text=BY_KIND.text)
        d.key_then_wait(_in_focus(tile), "Right")
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            d.key("Return")
        d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
        with d.expect(_in_focus(tile)), d.expect(SIGNS_ENTERED):
            d.go_back()
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_in_focus(by_year[0])), d.expect(SIGNS_ENTERED):
            d.key("Return")
        to_the_story_and_out()

    to_the_story_and_out()
    memory.assert_round_trips_leave_nothing(d, round_trip)
