"""The wall of sound effects: the noises Barks lettered, a full-window screen.

The reader moves about it with the remote's six keys (``docs/plans/sound-effects-wall.md``):
the arrows from tile to tile, Return onto the tile's own story, and Escape to the bar. The
first tap on a tile puts the focus on it, and the next opens its story. A story opened from
a tile is left by Go Back, which opens the wall again on that tile.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from barks_reader.core.sound_effects import SoundEffectTile
    from gui_driver import Driver

SOUND_EFFECTS_ENTERED = pattern(markers.SCREEN_ENTERED, name="sound_effects")
MAIN_FROM_SOUND_EFFECTS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SOUND_EFFECTS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")
RESUMED = pattern(markers.SOUND_EFFECTS_RESUMED)


def _in_focus(tile: SoundEffectTile) -> str:
    return pattern(markers.NAV_FOCUS, widget=f'SoundEffectTileButton "{tile.word}"')


def _up() -> str:
    return pattern(markers.SOUND_EFFECTS_WALL_UP, tiles=str(len(expected.sound_effects())))


def _open_the_sound_effects_from_its_node(boot: AppBoot) -> Driver:
    """Boot on The Stories, walk down to its row and press it."""
    if not expected.sound_effects_file().is_file():
        pytest.skip(f"no sound effects wall here: {expected.sound_effects_file()}")
    d = boot(nodes.THE_STORIES)
    d.select_node(nodes.SOUND_EFFECTS)
    with (
        d.expect(markers.SOUND_EFFECTS_NODE_PRESSED),
        d.expect(markers.SOUND_EFFECTS_ACTIVE),
        d.expect(markers.SOUND_EFFECTS_OPENED),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_in_focus(expected.sound_effects()[0])),
        d.expect(_up()),
    ):
        d.key("Return")
    return d


def test_the_sound_effects_open_and_close_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_sound_effects_from_its_node(boot)
    # The arrows are the wall's: unlike By the Numbers, none of them leaves the screen.
    for arrow in ("Left", "Up", "Right", "Down"):
        d.key(arrow)
    d.settle()
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_SOUND_EFFECTS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.SOUND_EFFECTS

    with d.expect(markers.SOUND_EFFECTS_OPENED), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(markers.SOUND_EFFECTS_OPENED) == d.match_count(
        markers.SOUND_EFFECTS_CLOSING
    )


def test_escape_in_the_bar_goes_back_to_the_sound_effects(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")


def test_the_arrows_go_from_tile_to_tile_and_down_the_wall(boot: AppBoot) -> None:
    """Right is the next tile, and Down and then Up the one it was, past the foot of the view."""
    tiles = expected.sound_effects()
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(_in_focus(tiles[1]), "Right")
    d.key_then_wait(_in_focus(tiles[2]), "Right")
    d.key_then_wait(_in_focus(tiles[1]), "Left")
    rows = 14  # more than a page has
    for _ in range(rows):
        d.key("Down")
    d.settle()
    _, shown = taps.targets(d)
    words = [each.text for each in shown if each.kind == "SoundEffectTileButton"]
    assert tiles[1].word not in words

    before = d.match_count(_in_focus(tiles[1]))
    for _ in range(rows):
        d.key("Up")
    d.settle()
    assert d.match_count(_in_focus(tiles[1])) == before + 1
    _, shown = taps.targets(d)
    assert any(each.text == tiles[1].word and each.whole for each in shown)


def test_a_story_is_opened_from_its_tile_and_go_back_returns_to_it(boot: AppBoot) -> None:
    """Return opens the story of the tile in focus at its page; back is the same tile."""
    tile = expected.sound_effects()[2]
    assert tile.page is not None
    d = _open_the_sound_effects_from_its_node(boot)
    d.key_then_wait(_in_focus(expected.sound_effects()[1]), "Right")
    d.key_then_wait(_in_focus(tile), "Right")
    with (
        d.expect(
            pattern(
                markers.SOUND_EFFECTS_STORY_OPENING,
                title=tile.title.name,
                page=tile.page,
                word=tile.word,
            )
        ),
        d.expect(markers.SOUND_EFFECTS_CLOSING),
        d.expect(MAIN_FROM_SOUND_EFFECTS),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(pattern(markers.GOTO_PAGE_OFFERED, page=tile.page)),
        d.expect(markers.ENTERED_BOTTOM_FOCUS_AT_PORTAL),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")

    # A keyboard jump leaves the keys on the title view; Escape hands them back to the tree.
    d.key_then_wait(markers.EXITED_BOTTOM_FOCUS, "Escape")
    with (
        d.expect(pattern(markers.GOING_BACK_TO_NODE, name=nodes.SOUND_EFFECTS)),
        d.expect(pattern(markers.SOUND_EFFECTS_RESUMED, word=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
        d.expect(_up()),
    ):
        d.go_back()

    # Closed by the bar, it opens on its first tile.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.SOUND_EFFECTS_CLOSING), d.expect(MAIN_ENTERED):
        d.key("Return")
    with d.expect(_in_focus(expected.sound_effects()[0])), d.expect(SOUND_EFFECTS_ENTERED):
        d.key("Return")
    assert d.match_count(RESUMED) == 1


def test_a_tap_goes_to_a_tile_and_the_next_opens_its_story(boot: AppBoot) -> None:
    """The first tap says what the tile is; only the second leaves the wall."""
    tile = expected.sound_effects()[7]
    d = _open_the_sound_effects_from_its_node(boot)
    d.settle()
    taps.tap_then_wait(d, _in_focus(tile), kind="SoundEffectTileButton", text=tile.word)
    d.settle()
    assert d.match_count(markers.SOUND_EFFECTS_CLOSING) == 0
    with (
        d.expect(
            pattern(markers.SOUND_EFFECTS_STORY_OPENING, title=tile.title.name, word=tile.word)
        ),
        d.expect(
            pattern(markers.NEW_SELECTED_NODE, name=tile.title.name, previous=nodes.SOUND_EFFECTS)
        ),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, kind="SoundEffectTileButton", text=tile.word)
    # A tap leaves the keys with the tree, so Go Back needs no Escape first.
    with (
        d.expect(pattern(markers.SOUND_EFFECTS_RESUMED, word=tile.word)),
        d.expect(_in_focus(tile)),
        d.expect(SOUND_EFFECTS_ENTERED),
    ):
        d.go_back()
