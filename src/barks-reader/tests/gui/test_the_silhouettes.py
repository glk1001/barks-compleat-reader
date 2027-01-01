"""The wall of silhouettes: the best of them, a full-window screen.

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
from barks_reader.core.silhouette_wall import BY_KIND, BY_YEAR, SILHOUETTE_WALL

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.silhouette_wall import SilhouetteTile
    from barks_reader.core.wall import WallOrder
    from gui_driver import Driver

WALL = SILHOUETTE_WALL.log_name
OPENED = pattern(markers.WALL_OPENED, wall=WALL)
CLOSING = pattern(markers.WALL_CLOSING, wall=WALL)
SILHOUETTES_ENTERED = pattern(markers.SCREEN_ENTERED, name="silhouettes")
MAIN_FROM_SILHOUETTES = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SILHOUETTES)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _in_focus(tile: SilhouetteTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'WallTileButton "{logged_text(tile.name)}"')


def _in_the_order(order: WallOrder[SilhouetteTile]) -> str:
    return pattern(markers.WALL_ORDER_CHANGED, wall=WALL, order=order.text)


def _open_the_silhouettes_from_their_node(
    boot: AppBoot, ini: dict[str, str] | None = None
) -> Driver:
    """Boot on Explorations, walk down to their row and press it."""
    tiles = expected.silhouettes()
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.SILHOUETTES)
    with (
        d.expect(markers.SILHOUETTES_NODE_PRESSED),
        d.expect(markers.SILHOUETTES_ACTIVE),
        d.expect(OPENED),
        d.expect(SILHOUETTES_ENTERED),
        d.expect(_in_focus(tiles[0])),
        d.expect(pattern(markers.WALL_UP, wall=WALL, tiles=str(len(tiles)))),
    ):
        d.key("Return")
    return d


def test_the_silhouettes_open_and_close(boot: AppBoot) -> None:
    """Escape is on Close and Return closes, and so does a tap."""
    d = _open_the_silhouettes_from_their_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_SILHOUETTES), d.expect(MAIN_ENTERED):
        d.key("Return")
    assert d.current_node() == nodes.SILHOUETTES

    with d.expect(OPENED), d.expect(SILHOUETTES_ENTERED):
        d.key("Return")  # the node is still selected
    with d.expect(CLOSING), d.expect(MAIN_FROM_SILHOUETTES), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")


def test_the_bar_puts_the_silhouettes_by_kind_and_back(boot: AppBoot) -> None:
    """Left of Close, by the remote; and back to the order of their years by a tap."""
    by_year = expected.silhouettes()
    by_kind = BY_KIND.arrange(by_year)
    d = _open_the_silhouettes_from_their_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    with d.expect(_in_the_order(BY_KIND)), d.expect(_in_focus(by_kind[0])):
        d.key("Return")
    d.key_then_wait(_in_focus(by_kind[1]), "Right")

    with d.expect(_in_the_order(BY_YEAR)), d.expect(_in_focus(by_year[0])):
        taps.tap(d, text=BY_YEAR.text)


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_story_is_opened_from_its_silhouette_and_go_back_returns_there(
    boot: AppBoot, layout: str
) -> None:
    """Return opens the story at the silhouette's page; back is the same tile."""
    first, second, tile = expected.silhouettes()[:3]
    assert tile.page is not None
    d = _open_the_silhouettes_from_their_node(boot, {"main_screen_layout": layout})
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
        d.expect(MAIN_FROM_SILHOUETTES),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SILHOUETTES)
        ),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=tile.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.SILHOUETTES)),
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.name)),
        d.expect(_in_focus(tile)),
        d.expect(SILHOUETTES_ENTERED),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(first)), d.expect(SILHOUETTES_ENTERED):
        d.key("Return")


def test_round_trips_to_the_silhouettes_and_a_story_leave_nothing_behind(boot: AppBoot) -> None:
    """By kind, to a story, back to the wall, and out: again and again.

    The sound effects' own such test scrolls the wall, on the spread, and the characters'
    goes out to a list. This one goes out to a story and comes back, as the splashes' does,
    on one page.
    """
    by_year = expected.silhouettes()
    tile = BY_KIND.arrange(by_year)[1]
    d = _open_the_silhouettes_from_their_node(boot, {"main_screen_layout": SINGLE_PAGE})

    def to_the_story_and_out() -> None:
        with d.expect(_in_the_order(BY_KIND)):
            taps.tap(d, text=BY_KIND.text)
        d.key_then_wait(_in_focus(tile), "Right")
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            d.key("Return")
        d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
        with d.expect(_in_focus(tile)), d.expect(SILHOUETTES_ENTERED):
            d.go_back()
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_in_focus(by_year[0])), d.expect(SILHOUETTES_ENTERED):
            d.key("Return")
        to_the_story_and_out()

    to_the_story_and_out()
    memory.assert_round_trips_leave_nothing(d, round_trip)
