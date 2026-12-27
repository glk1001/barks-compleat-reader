"""The wall of characters: one tile for each character Barks drew, a full-window screen.

It is the sound effects' screen with another wall on it, so `test_the_sound_effects.py` has
the tests of how a wall works. These are of what is this one's own: its row in the tree, its
tiles in the order of its file and in the Main Index's, and the story each opens.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.character_wall import A_TO_Z, CHARACTERS_WALL, MOST_STORIES
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.character_wall import CharacterTile
    from barks_reader.core.wall import WallOrder
    from gui_driver import Driver

WALL = CHARACTERS_WALL.log_name
OPENED = pattern(markers.WALL_OPENED, wall=WALL)
CLOSING = pattern(markers.WALL_CLOSING, wall=WALL)
CHARACTERS_ENTERED = pattern(markers.SCREEN_ENTERED, name="characters")
MAIN_FROM_CHARACTERS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_CHARACTERS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _in_focus(tile: CharacterTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'WallTileButton "{tile.name}"')


def _in_the_order(order: WallOrder[CharacterTile]) -> str:
    return pattern(markers.WALL_ORDER_CHANGED, wall=WALL, order=order.text)


def _opening(tile: CharacterTile) -> str:
    return pattern(
        markers.WALL_STORY_OPENING,
        wall=WALL,
        title=tile.title.name,
        page=tile.page,
        name=tile.name,
    )


def _open_the_characters_from_its_node(boot: AppBoot, ini: dict[str, str] | None = None) -> Driver:
    """Boot on Explorations, walk down to its row and press it."""
    if not expected.characters_file().is_file():
        pytest.skip(f"no characters wall here: {expected.characters_file()}")
    tiles = expected.characters()
    d = boot(nodes.EXPLORATIONS, ini=ini)
    d.select_node(nodes.CHARACTERS)
    with (
        d.expect(markers.CHARACTERS_NODE_PRESSED),
        d.expect(markers.CHARACTERS_ACTIVE),
        d.expect(OPENED),
        d.expect(CHARACTERS_ENTERED),
        d.expect(_in_focus(tiles[0])),
        d.expect(pattern(markers.WALL_UP, wall=WALL, tiles=str(len(tiles)))),
    ):
        d.key("Return")
    return d


def test_the_characters_open_and_close(boot: AppBoot) -> None:
    """Escape is on Close and Return closes, and so does a tap."""
    d = _open_the_characters_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_FROM_CHARACTERS), d.expect(MAIN_ENTERED):
        d.key("Return")
    assert d.current_node() == nodes.CHARACTERS

    with d.expect(OPENED), d.expect(CHARACTERS_ENTERED):
        d.key("Return")  # the node is still selected
    with d.expect(CLOSING), d.expect(MAIN_FROM_CHARACTERS), d.expect(MAIN_ENTERED):
        taps.tap(d, text="Close")


def test_the_bar_files_the_characters_as_the_main_index_does_and_back(boot: AppBoot) -> None:
    """Left of Close, by the remote; and back to those of the most stories by a tap."""
    by_stories = expected.characters()
    by_name = A_TO_Z.arrange(by_stories)
    d = _open_the_characters_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    with d.expect(_in_the_order(A_TO_Z)), d.expect(_in_focus(by_name[0])):
        d.key("Return")
    d.key_then_wait(_in_focus(by_name[1]), "Right")

    with d.expect(_in_the_order(MOST_STORIES)), d.expect(_in_focus(by_stories[0])):
        taps.tap(d, text=MOST_STORIES.text)


def test_a_story_is_opened_from_its_character_and_go_back_returns_there(boot: AppBoot) -> None:
    """Return opens the story the picture is from, at its page; back is the same tile."""
    first, second, tile = expected.characters()[:3]
    assert tile.page is not None
    d = _open_the_characters_from_its_node(boot)
    d.key_then_wait(_in_focus(second), "Right")
    d.key_then_wait(_in_focus(tile), "Right")
    with (
        d.expect(_opening(tile)),
        d.expect(CLOSING),
        d.expect(MAIN_FROM_CHARACTERS),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.CHARACTERS)
        ),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=tile.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.CHARACTERS)),
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.name)),
        d.expect(_in_focus(tile)),
        d.expect(CHARACTERS_ENTERED),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(first)), d.expect(CHARACTERS_ENTERED):
        d.key("Return")


def test_a_tap_goes_to_a_character_and_the_next_opens_the_story(boot: AppBoot) -> None:
    """The first tap says who it is; the line under the wall opens the story as well."""
    first, tile = expected.characters()[:2]
    d = _open_the_characters_from_its_node(boot, {"main_screen_layout": SINGLE_PAGE})
    d.settle()
    taps.tap_then_wait(d, _in_focus(tile), kind="WallTileButton", text=tile.name)
    d.settle()
    assert d.match_count(CLOSING) == 0
    with d.expect(_opening(tile)), d.expect(MAIN_ENTERED):
        taps.tap(d, kind="WallTileButton", text=tile.name)
    # A tap leaves the keys with the tree, so Go Back needs no Escape first.
    with d.expect(_in_focus(tile)), d.expect(CHARACTERS_ENTERED):
        d.go_back()
    d.key_then_wait(_in_focus(first), "Left")
    with d.expect(_opening(first)), d.expect(MAIN_ENTERED):
        taps.tap(d, kv_id="wall_caption")
