"""The atlas: The Stories' map of where they go, a full-window screen.

So far the screen is its frame (``docs/plans/atlas.md``): these open it from its node
and leave it by each way there is. Go Back onto its node opens it again, but no jump
leaves that node until a story can be opened from the map, so that path is tested then.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from barks_gui import nodes, taps
from barks_reader.core import log_markers as markers
from barks_reader.core.log_markers import pattern

if TYPE_CHECKING:
    from barks_gui.harness import AppBoot
    from gui_driver import Driver

ATLAS_ENTERED = pattern(markers.SCREEN_ENTERED, name="atlas")
MAIN_FROM_ATLAS = pattern(markers.MAIN_SCREEN_ACTIVE, origin=markers.FROM_ATLAS)
MAIN_ENTERED = pattern(markers.SCREEN_ENTERED, name="main_screen")


def _open_the_atlas_from_its_node(boot: AppBoot) -> Driver:
    """Boot on The Stories, walk down to the Atlas row and press it."""
    d = boot(nodes.THE_STORIES)
    d.select_node(nodes.ATLAS)
    with (
        d.expect(markers.ATLAS_NODE_PRESSED),
        d.expect(markers.ATLAS_ACTIVE),
        d.expect(markers.ATLAS_OPENED),
        d.expect(ATLAS_ENTERED),
    ):
        d.key("Return")
    return d


def test_the_atlas_opens_and_closes_both_ways(boot: AppBoot) -> None:
    """Escape lands on the bar's Close and Return closes, as in the readers; so does a tap."""
    d = _open_the_atlas_from_its_node(boot)
    # The arrows are the map's: unlike By the Numbers, none of them leaves the screen.
    for arrow in ("Left", "Up", "Right", "Down"):
        d.key(arrow)
    d.settle()
    assert d.match_count(markers.ATLAS_CLOSING) == 0
    assert not d.in_menu_mode()

    # MAIN_FROM_ATLAS is logged as the transition starts; the main screen's entered
    # line, once it ends. That line is already in the log from boot, so only a NEW
    # one counts.
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with (
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(MAIN_ENTERED),
    ):
        d.key("Return")
    assert d.current_node() == nodes.ATLAS

    with d.expect(markers.ATLAS_OPENED), d.expect(ATLAS_ENTERED):
        d.key("Return")  # the node is still selected
    with (
        d.expect(markers.ATLAS_CLOSING),
        d.expect(MAIN_FROM_ATLAS),
        d.expect(MAIN_ENTERED),
    ):
        taps.tap(d, text="Close")
    assert d.match_count(markers.ATLAS_OPENED) == d.match_count(markers.ATLAS_CLOSING)


def test_escape_in_the_bar_goes_back_to_the_atlas(boot: AppBoot) -> None:
    """A second Escape leaves the bar and not the screen: only Close closes."""
    d = _open_the_atlas_from_its_node(boot)
    d.key_then_wait(d.MENU_ENTERED, "Escape")
    d.key_then_wait(d.MENU_EXITED, "Escape")
    assert d.match_count(markers.ATLAS_CLOSING) == 0

    d.key_then_wait(d.MENU_ENTERED, "Escape")
    with d.expect(markers.ATLAS_CLOSING), d.expect(MAIN_FROM_ATLAS), d.expect(MAIN_ENTERED):
        d.key("Return")
