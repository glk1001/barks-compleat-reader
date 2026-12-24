"""The wall of sound effects: the noises Barks lettered, a full-window screen.

So far the screen is its frame (``docs/plans/sound-effects-wall.md``): these open it from its
node and leave it by each way there is. Go Back onto its node opens it again, but no jump
leaves that node until a story can be opened from a tile, so that path is tested then.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from barks_gui import expected, nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

SOUND_EFFECTS_ENTERED = pattern(markers.SCREEN_ENTERED, name="sound_effects")
MAIN_FROM_SOUND_EFFECTS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_SOUND_EFFECTS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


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
    ):
        d.key("Return")
    return d


def test_the_sound_effects_open_and_close_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_sound_effects_from_its_node(boot)
    # The arrows are the page's: unlike By the Numbers, none of them leaves the screen.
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
