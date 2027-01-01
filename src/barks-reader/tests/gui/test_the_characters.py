"""The wall of characters: one tile for each character Barks drew, a full-window screen.

It is the sound effects' screen with another wall on it, so `test_the_sound_effects.py` has
the tests of how a wall works. These are of what is this one's own: its row in the tree, its
tiles in the order of its file and in the Main Index's, the story each opens, and the list of
a character's stories.
"""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, memory, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.character_wall import A_TO_Z, CHARACTERS_WALL, MOST_STORIES
from barks_reader.core.log_markers import pattern
from barks_reader.core.main_layout import SINGLE_PAGE, TWO_PAGE_SPREAD

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.character_wall import CharacterTile
    from barks_reader.core.wall import WallOrder
    from gui_driver import Driver

WALL = CHARACTERS_WALL.log_name
ALL_STORIES = "All stories"
OPENED = pattern(markers.WALL_OPENED, wall=WALL)
CLOSING = pattern(markers.WALL_CLOSING, wall=WALL)
CHARACTERS_ENTERED = pattern(markers.SCREEN_ENTERED, name="characters")
MAIN_FROM_CHARACTERS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_CHARACTERS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _in_focus(tile: CharacterTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'WallTileButton "{tile.name}"')


def _in_the_order(order: WallOrder[CharacterTile]) -> str:
    return pattern(markers.WALL_ORDER_CHANGED, wall=WALL, order=order.text)


def _panel_up(tile: CharacterTile) -> str:
    """Return the line of its panel, which the words and their buttons come with."""
    return pattern(markers.WALL_PANEL_UP, wall=WALL, name=tile.name)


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
    """The first tap says who it is; the words beside the panel open the story as well."""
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
    with d.expect(_in_focus(first)), d.expect(_panel_up(first)):
        d.key("Left")
    with d.expect(_opening(first)), d.expect(MAIN_ENTERED):
        taps.tap(d, kv_id="wall_panel_words")


@pytest.mark.parametrize("layout", [SINGLE_PAGE, TWO_PAGE_SPREAD])
def test_a_characters_stories_are_listed_in_the_tree_and_go_back_returns(
    boot: AppBoot, layout: str
) -> None:
    """The button by the name is there for a character in several stories, not for Donald."""
    by_stories = expected.characters()
    index, tile = next((i, t) for i, t in enumerate(by_stories) if t.stories > 1)
    d = _open_the_characters_from_its_node(boot, {"main_screen_layout": layout})
    _, shown = taps.targets(d)
    assert not [each for each in shown if each.text == ALL_STORIES]
    with d.expect(_panel_up(tile)):
        for step in by_stories[1 : index + 1]:
            d.key_then_wait(_in_focus(step), "Right")

    # Escape is on Close, and the button is the first of those the keys reach from the bar.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key("Left")
    d.key("Left")
    d.key("Left")
    list_opens = (
        pattern(markers.WALL_STORIES_OPENING, wall=WALL, name=tile.name),
        CLOSING,
        MAIN_FROM_CHARACTERS,
        pattern(markers.GOTO_TAG, tag=tile.name),
        MAIN_ENTERED,
    )
    with contextlib.ExitStack() as stack:
        for line in list_opens:
            stack.enter_context(d.expect(line))
        d.key("Return")
    assert d.current_node().startswith(tile.name)
    # The keys are on the tree, with the first of the stories a step down.
    with d.expect(pattern(markers.NEW_SELECTED_NODE, previous=d.current_node())):
        d.key("Down")

    with (
        d.expect(pattern(markers.WALL_RESUMED, wall=WALL, name=tile.name)),
        d.expect(_in_focus(tile)),
        d.expect(_panel_up(tile)),
        d.expect(CHARACTERS_ENTERED),
    ):
        d.go_back()
    with contextlib.ExitStack() as stack:
        for line in list_opens:
            stack.enter_context(d.expect(line))
        taps.tap(d, text=ALL_STORIES)


def test_round_trips_to_the_characters_and_a_list_leave_nothing_behind(boot: AppBoot) -> None:
    """To a character's stories in the tree, back to the wall, and out: again and again.

    The sound effects' own such test goes about the wall, on the spread. This one is on one
    page, and by the way out that only this wall has.
    """
    by_stories = expected.characters()
    index, tile = next((i, t) for i, t in enumerate(by_stories) if t.stories > 1)
    d = _open_the_characters_from_its_node(boot, {"main_screen_layout": SINGLE_PAGE})

    def to_the_list_and_out() -> None:
        with d.expect(_panel_up(tile)):
            for step in by_stories[1 : index + 1]:
                d.key_then_wait(_in_focus(step), "Right")
        with d.expect(pattern(markers.GOTO_TAG, tag=tile.name)), d.expect(MAIN_ENTERED):
            taps.tap(d, text=ALL_STORIES)
        with d.expect(_in_focus(tile)), d.expect(CHARACTERS_ENTERED):
            d.go_back()
        d.settle()
        with d.expect(CLOSING), d.expect(MAIN_ENTERED):
            taps.tap(d, text="Close")

    def round_trip() -> None:
        with d.expect(_in_focus(by_stories[0])), d.expect(CHARACTERS_ENTERED):
            d.key("Return")
        to_the_list_and_out()

    to_the_list_and_out()
    memory.assert_round_trips_leave_nothing(d, round_trip)
